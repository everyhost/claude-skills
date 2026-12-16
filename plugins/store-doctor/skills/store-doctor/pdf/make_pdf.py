#!/usr/bin/env python3
"""Make the branded copies of a finished report: an HTML page and, where a
Chrome-family browser is installed, a PDF.

Why this exists
  The report is plain text, so that it can be checked, compared from month to
  month and loaded into ticket systems. The person who receives it wants a
  document they can open, print and pass on. This makes one from the checked
  text, without changing a word, and puts the Store Doctor and EveryHost names,
  logos and website on it.

What it does
  1. Reads the report and runs the report check on it (scripts/report_check.py).
     If the check finds a problem it stops and writes nothing: a branded copy of
     a text that has not passed would look finished when it is not.
  2. Writes <name>.html into the folder given with --out. It is one page that
     holds its own pictures and styles and loads nothing from the internet.
  3. If Google Chrome, Chromium, Microsoft Edge or Brave is installed, asks it to
     print that page to <name>.pdf. The browser runs with a new, empty profile in
     a temporary folder that is deleted afterwards, so it never touches the
     person's own browser, accounts or history.

What it never does
  It never writes inside the project folder, never changes the report, never
  sends anything anywhere, and never installs anything. It is the only helper in
  this skill that writes files. The scripts in scripts/ only read.

Use
  python3 pdf/make_pdf.py --report REPORT.md --out FOLDER --project PROJECT
  --project is the shop's project folder. It is used to refuse an --out folder
  inside it, and by the report check to confirm the report is about that shop.

Standard library only.
"""
import argparse
import base64
import html
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import report_check  # noqa: E402  (the skill's own report check, read-only)

ASSETS = os.path.join(HERE, "assets")
WEBSITE = "https://everyhost.co.uk"
WEBSITE_TEXT = "everyhost.co.uk"
MADE_BY = ("Made with Store Doctor by EveryHost, %s. The findings come from the shop's own code, read by an AI model, "
           "as part 7 explains. They are not an audit or a certificate from EveryHost.")
CLOSING = "Store Doctor is made by EveryHost. %s"
SCREEN_NOTE = ("This is your Store Doctor report as a web page. To keep it as a PDF, choose Print (Ctrl+P, or Cmd+P on a Mac), "
               "then Save as PDF. This note is left off the printed copy.")
LIGHTS = {"\U0001F534": "red", "\U0001F7E0": "amber"}          # the dots the report format uses
BROWSERS = [
    ("Google Chrome", ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                       "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                       "%PROGRAMFILES%\\Google\\Chrome\\Application\\chrome.exe",
                       "%PROGRAMFILES(X86)%\\Google\\Chrome\\Application\\chrome.exe",
                       "%LOCALAPPDATA%\\Google\\Chrome\\Application\\chrome.exe"],
     ["google-chrome", "google-chrome-stable", "chrome"]),
    ("Chromium", ["/Applications/Chromium.app/Contents/MacOS/Chromium"], ["chromium", "chromium-browser"]),
    ("Microsoft Edge", ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                        "%PROGRAMFILES(X86)%\\Microsoft\\Edge\\Application\\msedge.exe",
                        "%PROGRAMFILES%\\Microsoft\\Edge\\Application\\msedge.exe"],
     ["microsoft-edge", "microsoft-edge-stable", "msedge"]),
    ("Brave", ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"], ["brave-browser", "brave"]),
]

CSS = """
@page { size: A4; margin: 15mm 15mm 17mm 15mm;
  @bottom-left { content: "Store Doctor by EveryHost  \\00B7  everyhost.co.uk"; font: 7.5pt Helvetica, Arial, sans-serif; color: #64748B; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 7.5pt Helvetica, Arial, sans-serif; color: #64748B; } }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: Inter, "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 9.5pt; line-height: 1.45; color: #0F172A; margin: 0; }
h1, h2, h3 { font-family: "Space Grotesk", "Helvetica Neue", Helvetica, Arial, sans-serif; line-height: 1.25; }
a { color: #157AAC; }
.cover { background: #020817; color: #F8FAFC; border-radius: 10px; padding: 14px 22px 18px; }
.cover .brand { display: flex; justify-content: space-between; align-items: center; }
.cover .sd { height: 88px; margin: -6px 0 -6px -18px; }
.cover .by { display: flex; align-items: center; gap: 8px; color: #94A3B8; font-size: 8.5pt; }
.cover .eh { height: 26px; }
.cover h1 { font-size: 19pt; margin: 6px 0 4px; color: #F8FAFC; word-break: break-word; }
.cover .meta { color: #94A3B8; font-size: 8.5pt; margin: 0; }
.made-by { font-size: 8pt; color: #475569; margin: 8px 2px 4px; }
h2 { font-size: 13pt; border-bottom: 2px solid #4EACE9; padding-bottom: 3px; margin: 22px 0 8px; break-after: avoid; }
.glance h2 { border-bottom-color: #F97316; margin-top: 14px; }
.glance ul { list-style: none; padding: 0; margin: 0 0 8px; }
.glance li { padding: 3px 0 3px 18px; text-indent: -18px; border-bottom: 1px solid #E2E8F0; break-inside: avoid; }
.glance li { padding: 5px 0 5px 18px; }
.glance .tag { color: #64748B; font-size: 8pt; white-space: nowrap; }
.screen-note { background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 6px; padding: 8px 12px; margin: 0 0 10px; font-size: 9.5pt; }
@media print { .screen-note { display: none; } }
@media screen { body { max-width: 860px; margin: 20px auto; padding: 0 16px; } }
.glance .tag a { color: #64748B; text-decoration: none; white-space: nowrap; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 7px; vertical-align: 0; text-indent: 0; }
.dot.red { background: #DC2626; }
.dot.amber { background: #F97316; }
.glance p { color: #475569; font-size: 8.5pt; }
h3 { font-size: 10.5pt; margin: 0 0 4px; break-after: avoid; }
section.finding { border-left: 4px solid #CBD5E1; padding: 4px 0 4px 10px; margin: 12px 0; }
section.sev-critical, section.sev-high { border-left-color: #DC2626; }
section.sev-medium { border-left-color: #F97316; }
section.sev-low { border-left-color: #94A3B8; }
ul, ol { padding-left: 18px; margin: 4px 0 8px; }
li { margin: 2px 0; }
p { margin: 4px 0 8px; }
table { border-collapse: collapse; width: 100%; font-size: 8.5pt; margin: 6px 0 10px; }
th, td { border: 1px solid #E2E8F0; padding: 4px 6px; text-align: left; vertical-align: top; }
th { background: #F1F5F9; }
tr { break-inside: avoid; }
code { font-family: Menlo, Consolas, "Liberation Mono", monospace; font-size: 8.3pt; background: #F1F5F9; padding: 0 2px; border-radius: 3px; overflow-wrap: anywhere; }
pre { font-family: Menlo, Consolas, "Liberation Mono", monospace; font-size: 7pt; background: #F8FAFC; border: 1px solid #E2E8F0;
      border-radius: 4px; padding: 8px; white-space: pre-wrap; overflow-wrap: anywhere; }
pre code { background: none; padding: 0; font-size: inherit; }
blockquote { border-left: 3px solid #4EACE9; margin: 6px 0; padding: 2px 10px; color: #334155; }
.closing { margin-top: 26px; border-top: 1px solid #E2E8F0; padding-top: 12px; display: flex; align-items: center; gap: 14px; font-size: 9pt; break-inside: avoid; }
.closing img { height: 22px; }
"""


# ------------------------------------------------------------ text to HTML

def picture(name):
    with open(os.path.join(ASSETS, name), "rb") as handle:
        return "data:image/png;base64," + base64.b64encode(handle.read()).decode("ascii")


def inline(text):
    """One line of report text as HTML. Everything is escaped first; links in the report stay plain text."""
    out = html.escape(text, quote=False)
    kept = []

    def keep(match):
        kept.append("<code>%s</code>" % match.group(1))
        return "\x00%d\x00" % (len(kept) - 1)

    out = re.sub(r"`([^`\n]+)`", keep, out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])", r"<em>\1</em>", out)
    out = re.sub(r"\[([^\]\n]+)\]\(([^)\s]+)\)", r"\1 (\2)", out)
    for mark, colour in LIGHTS.items():
        out = out.replace(mark, '<span class="dot %s" aria-hidden="true"></span>' % colour)
    return re.sub("\x00(\\d+)\x00", lambda match: kept[int(match.group(1))], out)


def anchor(finding_id):
    return "finding-" + re.sub(r"[^a-z0-9-]", "", finding_id.lower())


LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+\.)\s+(.*)$")


def render_list(lines, start):
    """A list, with one level of nesting, from line 'start'. Returns (html, next line)."""
    items, index = [], start
    base = len(LIST_ITEM.match(lines[start]).group(1))
    ordered = LIST_ITEM.match(lines[start]).group(2)[0].isdigit()
    while index < len(lines):
        found = LIST_ITEM.match(lines[index])
        if found and len(found.group(1)) <= base + 1:
            items.append([found.group(3), []])
            index += 1
        elif found and items:
            items[-1][1].append(lines[index][base + 2:] if lines[index][:base + 2].strip() == "" else lines[index].strip())
            index += 1
        elif lines[index].strip() and lines[index].startswith(" ") and items:
            items[-1][0] += " " + lines[index].strip()
            index += 1
        else:
            break
    tag = "ol" if ordered else "ul"
    parts = []
    for text, nested in items:
        inner = inline(text)
        if nested:
            sub, _ = render_list(nested, 0)
            inner += sub
        parts.append("<li>%s</li>" % inner)
    return "<%s>%s</%s>" % (tag, "".join(parts), tag), index


def render_table(rows):
    cells = [[cell.strip() for cell in row.strip().strip("|").split("|")] for row in rows]
    head, body = cells[0], [row for row in cells[1:] if not all(re.match(r"^:?-{2,}:?$", cell) for cell in row if cell)]
    out = ["<table><thead><tr>%s</tr></thead><tbody>" % "".join("<th>%s</th>" % inline(cell) for cell in head)]
    out += ["<tr>%s</tr>" % "".join("<td>%s</td>" % inline(cell) for cell in row) for row in body]
    return "".join(out) + "</tbody></table>"


def glance_groups(text):
    """What each line of the issue list covers, from the machine-readable copy at the end of the report."""
    for body in reversed(re.findall(r"(?ms)^```json[^\n]*\n(.*?)^```", text)):
        try:
            data = json.loads(body)
        except ValueError:
            continue
        if isinstance(data, dict) and "findings" in data:
            groups = data.get("at_a_glance")
            return [group if isinstance(group, dict) else {} for group in groups] if isinstance(groups, list) else []
    return []


def add_counts(chunk, groups):
    """After each Red or Amber line, a small link to the first finding it covers, with how many it covers."""
    remaining = iter(groups)

    def tag(match):
        group = next(remaining, {})
        ids = [str(one) for one in group.get("findings") or [] if re.match(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$", str(one))]
        if not ids:
            return match.group(0)
        return ' <span class="tag"><a href="#%s">%d finding%s in part 4</a></span></li>' % (
            anchor(ids[0]), len(ids), "" if len(ids) == 1 else "s")
    return re.sub(r"</li>", tag, chunk)


def render(text, glance_heading):
    """The report as HTML: (title, line under the title, body)."""
    lines = text.splitlines()
    title, meta, body = "", "", []
    index = 0
    while index < len(lines) and not lines[index].startswith("# "):
        index += 1
    if index < len(lines):
        title = lines[index][2:].strip()
        index += 1
    while index < len(lines) and not lines[index].startswith("## "):
        if lines[index].strip():
            meta = (meta + " " + lines[index].strip()).strip()
        index += 1
    lines = lines[index:]
    open_sections, glance_open = [], False

    def close_finding():
        while open_sections:
            body.append(open_sections.pop())

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            index += 1
            chunk = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                chunk.append(lines[index])
                index += 1
            body.append("<pre><code>%s</code></pre>" % html.escape("\n".join(chunk), quote=False))
            index += 1
        elif not stripped:
            index += 1
        elif line.startswith("## "):
            close_finding()
            if glance_open:
                body.append("</section>")
                glance_open = False
            if line.rstrip() == glance_heading:
                body.append('<section class="glance">')
                glance_open = True
            body.append("<h2>%s</h2>" % inline(line[3:].strip()))
            index += 1
        elif line.startswith("### "):
            close_finding()
            heading = line[4:].strip()
            ids = re.match(r"([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)\s*:", heading)
            severity = ""
            for later in lines[index + 1:]:
                if later.startswith("#"):
                    break
                found = re.search(r"\*\*Severity:?\*\*:?\s*(\w+)", later)
                if found:
                    severity = found.group(1).lower()
                    break
            body.append('<section class="finding sev-%s"%s>' % (re.sub(r"[^a-z]", "", severity),
                                                                 ' id="%s"' % anchor(ids.group(1)) if ids else ""))
            open_sections.append("</section>")
            body.append("<h3>%s</h3>" % inline(heading))
            index += 1
        elif stripped.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append(lines[index])
                index += 1
            body.append(render_table(rows))
        elif stripped.startswith(">"):
            chunk = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                chunk.append(re.sub(r"^\s*>\s?", "", lines[index]))
                index += 1
            body.append("<blockquote><p>%s</p></blockquote>" % inline(" ".join(chunk)))
        elif LIST_ITEM.match(line):
            chunk, index = render_list(lines, index)
            if glance_open:
                chunk = add_counts(chunk, glance_groups(text))
            body.append(chunk)
        else:
            chunk = []
            while index < len(lines) and lines[index].strip() and not re.match(r"^(#|```|\||>)", lines[index].strip()) \
                    and not LIST_ITEM.match(lines[index]):
                chunk.append(lines[index].strip())
                index += 1
            body.append("<p>%s</p>" % inline(" ".join(chunk)))
    close_finding()
    if glance_open:
        body.append("</section>")
    return title, meta, "\n".join(body)


def page(text, glance_heading):
    title, meta, body = render(text, glance_heading)
    link = '<a href="%s">%s</a>' % (WEBSITE, WEBSITE_TEXT)
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="en-GB"><head><meta charset="utf-8">',
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:\">",
        "<title>%s</title><style>%s</style></head><body>" % (html.escape(title or "Store check"), CSS),
        '<header class="cover"><div class="brand"><img class="sd" src="%s" alt="Store Doctor">'
        '<div class="by"><span>by</span><img class="eh" src="%s" alt="EveryHost"></div></div>' % (
            picture("store-doctor-logo-on-dark.png"), picture("everyhost-logo-white.png")),
        "<h1>%s</h1><p class=\"meta\">%s</p></header>" % (inline(title), inline(meta)),
        '<p class="screen-note">%s</p>' % SCREEN_NOTE,
        '<p class="made-by">%s</p>' % (MADE_BY % link),
        "<main>%s</main>" % body,
        '<footer class="closing"><img src="%s" alt="EveryHost"><p>%s</p></footer>' % (picture("everyhost-logo-colour.png"), CLOSING % link),
        "</body></html>",
    ])


# ------------------------------------------------------------ files and the browser

def inside(path, folder):
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def save(path, out_folder, data):
    """The one place this helper writes a file: inside the --out folder, nowhere else."""
    if not inside(os.path.dirname(os.path.abspath(path)), out_folder):
        raise SystemExit("Refusing to write outside the --out folder: %s" % path)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(data)


def find_browser():
    chosen = os.environ.get("STORE_DOCTOR_BROWSER")
    if chosen is not None:
        return ("the browser in STORE_DOCTOR_BROWSER", chosen) if chosen and os.access(chosen, os.X_OK) else (None, None)
    for name, paths, commands in BROWSERS:
        for path in paths:
            path = os.path.expanduser(os.path.expandvars(path))
            if "%" not in path and os.path.isfile(path) and os.access(path, os.X_OK):
                return name, path
        for command in commands:
            for folder in os.get_exec_path():
                path = os.path.join(folder, command)
                if os.path.isfile(path) and os.access(path, os.X_OK):
                    return name, path
    return None, None


def print_to_pdf(browser, html_path, pdf_path):
    """Ask the browser to print the page. Its profile lives in a temporary folder that is removed afterwards."""
    with tempfile.TemporaryDirectory(prefix="store-doctor-browser.") as profile:
        command = [browser, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                   "--disable-extensions", "--disable-sync", "--disable-background-networking", "--disable-component-update",
                   "--disable-default-apps", "--user-data-dir=" + profile, "--no-pdf-header-footer", "--print-to-pdf-no-header",
                   "--print-to-pdf=" + pdf_path, "file://" + os.path.abspath(html_path).replace(os.sep, "/")]
        try:
            subprocess.run(command, capture_output=True, timeout=120, check=False)
        except (OSError, subprocess.SubprocessError):
            return False
    try:
        with open(pdf_path, "rb") as handle:
            return handle.read(5) == b"%PDF-"
    except OSError:
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Make the branded HTML and PDF copies of a checked report.")
    parser.add_argument("--report", required=True, help="The report file that passed the report check.")
    parser.add_argument("--out", required=True, help="An existing folder, outside the project, for the copies.")
    parser.add_argument("--project", help="The shop's project folder.")
    parser.add_argument("--name", help="File name without an ending. Defaults to the report's own name.")
    parser.add_argument("--references", help=argparse.SUPPRESS)
    parser.add_argument("--today", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    result = {"html": None, "pdf": None, "browser": None, "say": []}

    def finish(code):
        json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
        sys.stdout.write("\n")
        return code

    if not os.path.isdir(args.out):
        result["say"].append("The --out folder does not exist. Make it first (outside the project), then run this again.")
        return finish(2)
    if args.project and inside(args.out, args.project):
        result["say"].append("The --out folder is inside the project. Nothing is ever written there. Choose a folder outside it.")
        return finish(2)
    with open(args.report, encoding="utf-8") as handle:
        text = handle.read()
    checked = report_check.check(text, references=args.references, today=args.today, project=args.project)
    if checked["result"] != "no-problems-found":
        result["problems"] = checked["problems"]
        result["say"].append("The report check found problems, so no copy was made. Fix the report, check it again, then run this again.")
        return finish(1)
    shape = report_check.load_format(args.references)
    name = args.name or os.path.splitext(os.path.basename(args.report))[0]
    html_path = os.path.join(args.out, name + ".html")
    save(html_path, args.out, page(text, shape.get("glance") or ""))
    result["html"] = os.path.abspath(html_path)
    browser_name, browser = find_browser()
    if browser:
        pdf_path = os.path.join(args.out, name + ".pdf")
        if print_to_pdf(browser, html_path, pdf_path):
            result["pdf"], result["browser"] = os.path.abspath(pdf_path), browser_name
    if result["pdf"]:
        result["say"].append("Give the person the PDF. The HTML page holds the same document.")
    elif browser:
        result["say"].append("%s was found but could not make the PDF, so the report was saved as a web page instead. Tell the "
                             "person: open the HTML file in any browser, choose Print, then Save as PDF. It looks the same as the "
                             "PDF would, and the page says this at the top." % browser_name)
    else:
        result["say"].append("No Chrome, Chromium, Edge or Brave browser was found on this computer, so the PDF could not be made "
                             "automatically and the report was saved as a web page instead. Tell the person: open the HTML file in "
                             "any browser, choose Print, then Save as PDF. It looks the same as the PDF would, and the page says "
                             "this at the top.")
    return finish(0)


if __name__ == "__main__":
    sys.exit(main())
