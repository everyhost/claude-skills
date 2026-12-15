#!/usr/bin/env python3
"""handover.py - the plain-English site-refine report: what we found, what we propose, and why.

One self-contained HTML document (screenshots embedded), optionally printed to an A4 PDF
with Chrome. Desktop and phone are kept apart all the way through: findings, changes,
before/after screenshots and numbers.

  python3 handover.py --root site-refine --out site-refine/handover/report.html --pdf --accent "#0F766E"

Sections: In short (recommendation, what it looks like, key numbers, what we need from you);
1 What we found; 2 The design (how it looks today, the direction, colours and type, the
pictures, the lead page at a glance: today and each proposal as rows of screens);
3 What we propose (each proposal: on desktop, on phones and iPads, on every screen; every
change people can see shown as Today and After pictures of that part of the page; the rest
in a short table; not done); 4 What stays protected; 5 How it checked itself;
6 Decisions for you; Files.

Reads (under --root): scope.json, handover/summary.json, baseline/*, review/findings.json
(or findings.md), review/design.json, proposals/*/changes.json (or CHANGES.md),
proposals/*/check/* (including sections.json from sections.py), images/ai-log.json,
check/audit.json, check/audit-review.md. Missing pieces are shown as missing, never filled in.
"""
import argparse
import base64
import datetime
import glob
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess


def shorten(text, n):
    """Cut long text at a word boundary and mark the cut, never mid-word."""
    text = text or ""
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("sr_report", os.path.join(HERE, "report.py"))
_report = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_report)
img_data = _report.img_data

CHROME = os.environ.get("CHROME_PATH", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
LABELS = {"a-polish": "A: Polish", "b-lift": "B: Lift"}
DEVICE_TITLE = {"desktop": "On desktop computers", "mobile": "On phones and iPads", "both": "On every screen size"}
DEVICE_AIM = {"desktop": "Aim: lighter and more human, with less data on screen.",
              "mobile": "Aim: shorter and easier to read, with the answer and the next step first.",
              "both": ""}
IMPACT_ORDER = {"high": 0, "medium": 1, "low": 2}
CSS = """:root{--accent:%ACCENT%}
*{box-sizing:border-box}
body{font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Arial,sans-serif;color:#1d1d1f;margin:0;background:#fff}
main{max-width:1000px;margin:0 auto;padding:28px 28px 60px}
header{border-bottom:4px solid var(--accent);padding-bottom:14px;margin-bottom:8px}
.logo{height:42px;width:auto;margin-bottom:10px}
h1{font-size:30px;margin:0 0 4px;line-height:1.2} h2{font-size:23px;color:var(--accent);margin:38px 0 10px;padding-top:8px;border-top:1px solid #e3e3e8}
h3{font-size:20px;margin:26px 0 4px} h4{font-size:16px;margin:20px 0 6px;color:#333}
.sub{color:#555;margin:0} .muted{color:#888} small{color:#666}
.callout{background:#f4f7fa;border-left:5px solid var(--accent);padding:12px 16px;margin:14px 0;border-radius:6px}
.callout p{margin:4px 0}
table{border-collapse:collapse;width:100%;margin:8px 0 14px;font-size:13.5px}
th,td{text-align:left;vertical-align:top;padding:6px 8px;border-bottom:1px solid #e6e6ea} th{background:#f6f6f8;font-weight:600}
table.numbers td:not(:first-child),table.numbers th:not(:first-child){text-align:center}
.impact{font-size:12px;padding:1px 7px;border-radius:9px;background:#eee} .impact.high{background:#fde2e1;color:#8a1c1c}
.impact.medium{background:#fff1d6;color:#7a4b00} .impact.low{background:#e8f1fb;color:#1d4f86}
.pass{color:#1a7f37;font-weight:600} .fail{color:#b42318;font-weight:600} .na{color:#777} .warn{color:#9a6700}
.status{margin:0 0 8px} .badge{background:var(--accent);color:#fff;font-size:12px;padding:2px 9px;border-radius:10px;vertical-align:middle}
.idea{font-size:16px} .aim{color:#555;font-style:italic;margin:0 0 8px} .facts{background:#f6f6f8;padding:6px 10px;border-radius:6px}
.device{margin:10px 0 20px;padding-left:12px;border-left:3px solid #e3e3e8}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:8px 0} .pair.w390{grid-template-columns:repeat(2,minmax(0,240px))}
figure{margin:0} figcaption{font-weight:600;font-size:13px;margin-bottom:4px}
figure img{width:100%;height:auto;border:1px solid #ddd;border-radius:6px} .missing{border:1px dashed #ccc;padding:30px;text-align:center;color:#999}
blockquote{margin:8px 0;padding:6px 12px;border-left:3px solid #ccc;color:#333} cite{display:block;color:#777;font-size:12.5px;font-style:normal}
.thumb{width:110px;height:auto;border-radius:4px} a{color:var(--accent)}
.change{margin:12px 0 20px;padding:10px 12px 12px;border:1px solid #e3e3e8;border-radius:8px}
.crop{overflow:hidden;border-radius:6px} .crop img{display:block;width:100%}
.chead{margin:0 0 8px;font-size:14.5px} .why{margin:8px 0 0;font-size:13.5px;color:#333} .meta{color:#777}
.change .pair.w390{grid-template-columns:repeat(2,minmax(0,200px))} .change .pair.w820{grid-template-columns:repeat(2,minmax(0,280px))}
.twocol{display:grid;grid-template-columns:1fr 1fr;gap:14px} .twocol .callout{margin:6px 0}
.direction{font-size:16px} .direction li{margin:3px 0}
.swatches{display:flex;flex-wrap:wrap;gap:14px;margin:6px 0 12px} .sw{display:flex;gap:8px;align-items:center;font-size:13px;line-height:1.3}
.sw span{width:36px;height:36px;border-radius:6px;border:1px solid #ccc;display:inline-block;flex:none}
.glance{margin:4px 0 16px} .glabel{margin:0 0 4px} .tiles{display:flex;flex-wrap:wrap;gap:4px;align-items:flex-start}
.tiles img{border:1px solid #ddd;border-radius:3px;height:auto} .tiles.w1440 img{width:160px} .tiles.w390 img{width:66px}
.more{align-self:center;color:#777;font-size:12.5px;padding:0 6px}
.kind{font-size:12px;padding:1px 7px;border-radius:9px;background:#eee;white-space:nowrap} .kind.real{background:#e3f4e8;color:#1a5c2e}
.kind.ai{background:#fff1d6;color:#7a4b00} .kind.needed{background:#fde2e1;color:#8a1c1c}
@media (max-width:700px){main{padding:16px} .pair,.pair.w390,.twocol{grid-template-columns:1fr 1fr} table{font-size:12.5px}}
@page{size:A4;margin:14mm 12mm}
@media print{body{font-size:11.5px} main{padding:0;max-width:none} h2{break-before:page;border-top:none;margin-top:0}
 h2.first{break-before:auto} h3,h4,.aim,.status,.chead,.glabel{break-after:avoid} tr,figure,blockquote,.pair,.callout,.sw,.change{break-inside:avoid}
 .tiles img{break-inside:avoid} .tiles.w1440 img{width:168px} .tiles.w390 img{width:62px} .change .pair.w390{grid-template-columns:repeat(2,145px)} .change .pair.w820{grid-template-columns:repeat(2,210px)} .change .pair.w390 figcaption,.change .pair.w820 figcaption{font-size:10.5px;white-space:nowrap} .change{padding:8px 10px 8px;margin:8px 0 12px} a{color:inherit;text-decoration:none}}
"""
MAX_CARDS = 12          # change cards with pictures per screen size per proposal; the rest go in a table
KIND = {"real": ("Your own photo", "real"), "supplier": ("Maker's photo", "real"),
        "ai-enhanced": ("AI-edited: needs your OK", "ai"), "needed": ("Still needed", "needed")}
HEX = re.compile(r"^#[0-9A-Fa-f]{3,8}$")


def jpeg_data(path, width_px, quality=72):
    """Picture -> JPEG data URI with macOS sips (PDFs keep JPEGs as they are, so the PDF stays small);
    falls back to report.py's WebP."""
    if shutil.which("sips") and path.lower().endswith((".png", ".jpg", ".jpeg")):
        tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False).name
        r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality), "--resampleWidth",
                            str(width_px), path, "--out", tmp], capture_output=True)
        try:
            if r.returncode == 0 and os.path.getsize(tmp) > 0:
                return "data:image/jpeg;base64," + base64.b64encode(open(tmp, "rb").read()).decode()
        finally:
            os.unlink(tmp)  # our own temp file
    return img_data(path, width_px)


def png_size(path):
    """Width and height of a PNG from its header (no image library needed)."""
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def screen_tiles(full_png, view_h, tile_px, max_tiles):
    """Cut a whole-page screenshot (1 px per CSS px) into screen-sized tiles, as small WebP data URIs.
    Uses <name>-full-2.png for pages longer than the first capture. Returns (uris, screens_left_out)."""
    parts = [p for p in (full_png, full_png.replace("-full.png", "-full-2.png")) if os.path.exists(p)]
    if not parts or not shutil.which("cwebp"):
        return [], 0
    tmpdir = tempfile.mkdtemp(prefix="sr-tiles-")
    uris, left = [], 0
    try:
        for n, part in enumerate(parts):
            size = png_size(part)
            if not size:
                continue
            w, h = size
            # shrink once, then cut tiles from the small copy (fast)
            small_w = tile_px * 2
            small = os.path.join(tmpdir, "small-%d.webp" % n)
            subprocess.run(["cwebp", "-quiet", "-q", "70", "-resize", str(small_w), "0", part, "-o", small], check=False)
            if not os.path.exists(small):
                continue
            f = small_w / float(w)
            y = 0   # each part starts a new screen; a short tile at the join is fine
            while y < h:
                if len(uris) >= max_tiles:
                    left += 1
                    y += view_h
                    continue
                ch = min(view_h, h - y)
                if ch < view_h * 0.15:
                    break
                out = os.path.join(tmpdir, "t%d.webp" % len(uris))
                subprocess.run(["cwebp", "-quiet", "-q", "60", "-crop", "0", str(int(y * f)), str(small_w),
                                str(max(1, int(ch * f))), small, "-o", out], check=False)
                if os.path.exists(out):
                    uris.append("data:image/webp;base64," + base64.b64encode(open(out, "rb").read()).decode())
                y += view_h
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)  # our own temp folder
    return uris, left
e = html.escape


def opt(*parts):
    p = os.path.join(*parts)
    if os.path.exists(p):
        try:
            with open(p) as f:
                return json.load(f)
        except ValueError:
            return None
    return None


def fmt_int(n):
    return "-" if n is None else "{:,}".format(int(round(n)))


def table(head, rows, cls=""):
    if not rows:
        return ""
    return "<table class='%s'><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
        cls, "".join("<th>%s</th>" % h for h in head),
        "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % c for c in r) for r in rows))


def para_list(items):
    return "<ul>%s</ul>" % "".join("<li>%s</li>" % e(str(x)) for x in items) if items else "<p class='muted'>None.</p>"


def proposal_names(R, scope):
    """Proposal folders: listed in scope.json, or any with changes.json or CHANGES.md (not the unchanged copy)."""
    if scope.get("proposals"):
        return list(scope["proposals"])
    out = []
    for d in sorted(glob.glob(os.path.join(R, "proposals", "*"))):
        n = os.path.basename(d)
        if os.path.isdir(d) and n not in ("base", "baseline", "current") and (
                os.path.exists(os.path.join(d, "changes.json")) or os.path.exists(os.path.join(d, "CHANGES.md"))):
            out.append(n)
    return out


def md_render(md):
    """Plain Markdown to HTML: headings, paragraphs, bullet and numbered lists, tables, bold, code.
    Wrapped lines are joined back together."""
    out, para, items, kind, rows = [], [], [], None, []

    def inline(t):
        t = html.escape(t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        return t.replace("-&gt;", "→")

    def join(parts):
        return "".join(("<br>" if i and p.startswith("->") else " " if i else "") + inline(p) for i, p in enumerate(parts))

    def flush():
        nonlocal para, items, kind, rows
        if para:
            out.append("<p>%s</p>" % join(para))
        if items:
            out.append("<%s>%s</%s>" % (kind, "".join("<li>%s</li>" % join(i) for i in items), kind))
        if rows:
            out.append("<table>%s</table>" % "".join(
                "<tr>%s</tr>" % "".join("<%s>%s</%s>" % ("th" if n == 0 else "td", inline(c.strip()), "th" if n == 0 else "td")
                                        for c in r) for n, r in enumerate(rows)))
        para, items, kind, rows = [], [], None, []

    for raw in md.splitlines():
        t = raw.strip()
        if not t:
            flush()
            continue
        if t.startswith("|"):
            if para or items:
                flush()
            cells = t.strip("|").split("|")
            if not all(set(c.strip()) <= set("-: ") for c in cells):
                rows.append(cells)
            continue
        if rows:
            flush()
        if t.startswith("#"):
            flush()
            out.append("<h4>%s</h4>" % inline(t.lstrip("# ")))
            continue
        m = re.match(r"^(\d+)[.)]\s+(.*)", t)
        if t.startswith(("- ", "* ")) or m:
            k = "ol" if m else "ul"
            if para or (kind and kind != k):
                flush()
            kind = k
            items.append([m.group(2) if m else t[2:]])
            continue
        if items:
            items[-1].append(t)
            continue
        para.append(t)
    flush()
    return "\n".join(out)


def print_pdf(html_path):
    """Print an HTML file to an A4 PDF next to it with headless Chrome. Returns the PDF path or None."""
    pdf = os.path.splitext(html_path)[0] + ".pdf"
    if not os.path.exists(CHROME):
        print("No Chrome at %s, so no PDF." % CHROME)
        return None
    prof = tempfile.mkdtemp(prefix="sr-pdf-")
    try:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
                        "--user-data-dir=" + prof, "--print-to-pdf=" + os.path.abspath(pdf),
                        "file://" + os.path.abspath(html_path)], capture_output=True, timeout=180)
    finally:
        shutil.rmtree(prof, ignore_errors=True)  # our own throwaway Chrome profile
    if os.path.exists(pdf):
        print("PDF: %s (%d KB)" % (pdf, os.path.getsize(pdf) / 1024))
        return pdf
    print("PDF could not be made; the HTML report is fine to send.")
    return None


def lh(dirpath, name, form):
    return opt(dirpath, "%s-%s.summary.json" % (name, form))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--page", default="home", help="page whose screenshots and numbers lead the report (default home)")
    ap.add_argument("--accent", default="#1F4E79", help="brand colour for headings (from the brand skill)")
    ap.add_argument("--logo", help="logo image file for the top of the report (from the brand skill)")
    ap.add_argument("--pdf", action="store_true", help="also print an A4 PDF next to the HTML with Chrome")
    a = ap.parse_args()
    R, PG = a.root, a.page
    B = os.path.join(R, "baseline")
    scope = opt(R, "scope.json") or {}
    summary = opt(R, "handover", "summary.json") or {}
    prot = opt(B, "protect.json") or {}
    domain = scope.get("domain") or prot.get("site_host", "the site")
    pages = list(scope.get("pages", {}).items())
    if not pages:
        txt = os.path.join(R, "pages-in-scope.txt")
        if os.path.exists(txt):
            pages = [tuple(l.split()[:2]) for l in open(txt) if len(l.split()) >= 2 and not l.startswith("#")]
    props = proposal_names(R, scope)
    changes = {P: opt(R, "proposals", P, "changes.json") for P in props}
    label = {P: (changes[P] or {}).get("name") or LABELS.get(P, P) for P in props}
    rounds = {P: opt(R, "proposals", P, "check", "rounds.json") or [] for P in props}
    gates = {P: opt(R, "proposals", P, "check", "gates.json") for P in props}
    findings_list = opt(R, "review", "findings.json")
    findings = {f.get("id"): f for f in (findings_list or [])}
    cache = {}

    def shot(path, width):
        key = (path, width)
        if key not in cache:
            cache[key] = jpeg_data(path, width) if os.path.exists(path) else None
        return cache[key]

    def page_facts(dirpath, name, w):
        return opt(dirpath, "screens", "%s-%s-page.json" % (name, w))

    def phone_problems(dirpath):
        taps = text = 0
        files = glob.glob(os.path.join(dirpath, "screens", "*-390-audit.json"))
        for f in files:
            d = opt(f) or {}
            taps += len(d.get("tap_targets_under_44px", []))
            text += len(d.get("text_under_16px", []))
        return (taps, text) if files else (None, None)

    def check_dir(P):
        return os.path.join(R, "proposals", P, "check")

    design = opt(R, "review", "design.json")
    secs = {P: opt(check_dir(P), "sections.json") for P in props}

    def impact_rank(ch):
        return min([IMPACT_ORDER.get(findings.get(f, {}).get("impact"), 3) for f in ch.get("fixes", [])] or [3])

    def fig(cap, uri, alt, note=None, crop=None):
        if uri and crop:  # show the top part only: the box is 1 wide by `crop` tall
            return ("<figure><figcaption>%s</figcaption><div class='crop' style='aspect-ratio:1/%.2f'>"
                    "<img src='%s' alt='%s'></div></figure>" % (e(cap), crop, uri, e(alt)))
        if uri:
            return "<figure><figcaption>%s</figcaption><img src='%s' alt='%s'></figure>" % (e(cap), uri, e(alt))
        return "<figure><figcaption>%s</figcaption><div class='missing'>%s</div></figure>" % (e(cap), e(note or "no picture"))

    def change_pairs(P, ch):
        """Today and After pictures of the part of the page this change touches (from sections.py), or ''."""
        s = ((secs.get(P) or {}).get("changes") or {}).get(ch.get("id"))
        if not s:
            return ""
        out = []
        # a new part: Today shows what sits in that spot now
        here = " here" if s.get("before_section") and s.get("before_section") != s.get("section") else ""
        tall = {"1440": 1.5, "820": 2.0, "390": 2.2}  # height/width shown at most, so one card fits a printed page

        def crop_for(path, w):
            size = png_size(path) if path and os.path.exists(path) else None
            return tall[w] if size and size[1] / max(size[0], 1) > tall[w] else None
        for w, word, px in (("1440", "desktop", 760), ("820", "iPad", 520), ("390", "phone", 380)):
            slot = (s.get("widths") or {}).get(w)
            if not slot or not slot.get("after"):
                continue
            b = shot(os.path.join(R, slot["before"]), px) if slot.get("before") else None
            a_ = shot(os.path.join(R, slot["after"]), px)
            if not a_:
                continue
            note = {"new: not on the page today": "New: not on the page today"}.get(slot.get("before_note"), slot.get("before_note"))
            bc = crop_for(os.path.join(R, slot["before"]), w) if slot.get("before") else None
            ac = crop_for(os.path.join(R, slot["after"]), w)
            out.append("<div class='pair w%s'>%s%s</div>" % (
                w, fig("Today%s, %s%s" % (here, word, " (top part)" if bc or slot.get("before_cut") else ""), b, "Today at %spx" % w, note, bc),
                fig("%s, %s%s" % (label[P], word, " (top part)" if ac or slot.get("after_cut") else ""), a_,
                    "%s at %spx" % (label[P], w), None, ac)))
        return "".join(out)

    def change_card(P, ch, pics=None):
        pics = pics if pics is not None else change_pairs(P, ch)
        if not pics:
            return ""
        fx = ", ".join("<a href='#%s'>%s</a>" % (e(f), e(f)) for f in ch.get("fixes", []))
        page = ((secs.get(P) or {}).get("changes") or {}).get(ch.get("id"), {}).get("page", "")
        pages = ch["pages"] if isinstance(ch.get("pages"), list) else [p for p in str(ch.get("pages", "") or "").split(", ") if p]
        where = ", ".join(p for p in pages if p != (page or "/"))
        return ("<div class='change'><p class='chead'><b>%s</b> %s</p>%s<p class='why'><b>Why:</b> %s "
                "<span class='meta'>· fixes %s · pictured on %s%s</span></p></div>" % (
                    e(ch.get("id", "")), e(ch.get("what", "")), pics, e(ch.get("why", "")), fx or "-", e(page or "/"),
                    " (also %s)" % e(shorten(where, 120)) if where else ""))

    # ---------- In short: key numbers ----------
    before_lh = os.path.join(B, "lighthouse-local")
    speed_note = "Speed scores compare the current site and the proposals served the same way on this computer."
    if not lh(before_lh, PG, "mobile"):
        before_lh = os.path.join(B, "lighthouse-live")
        speed_note = "Before speed scores are from the live site; proposals were measured on this computer."
    cols = [("Before", B, before_lh)] + [(label[P], check_dir(P), os.path.join(check_dir(P), "lighthouse")) for P in props]

    def lhval(d, form, key):
        s = lh(d, PG, form)
        if not s:
            return None
        return s["scores"].get(key) if key in s.get("scores", {}) else s.get(key)

    rows = []
    def addrow(name, fn):
        rows.append(["<b>%s</b>" % name] + [fn(c) for c in cols])
    addrow("Phone speed score (out of 100)", lambda c: fmt_int(lhval(c[2], "mobile", "performance")))
    addrow("Phone: main content appears in", lambda c: "-" if lhval(c[2], "mobile", "lcp_ms") is None
           else "%.1fs" % (lhval(c[2], "mobile", "lcp_ms") / 1000))
    addrow("Phone: screens to scroll (%s page)" % e(PG), lambda c: "-" if not page_facts(c[1], PG, 390)
           else "%.1f" % page_facts(c[1], PG, 390)["screens"])
    addrow("Phone: words on show (%s page)" % e(PG), lambda c: "-" if not page_facts(c[1], PG, 390)
           else fmt_int(page_facts(c[1], PG, 390)["words_shown"]))
    addrow("Phone: buttons too small to tap (all pages)", lambda c: fmt_int(phone_problems(c[1])[0]))
    addrow("Phone: text blocks too small (all pages)", lambda c: fmt_int(phone_problems(c[1])[1]))
    addrow("Desktop speed score (out of 100)", lambda c: fmt_int(lhval(c[2], "desktop", "performance")))
    addrow("Desktop: screens to scroll (%s page)" % e(PG), lambda c: "-" if not page_facts(c[1], PG, 1440)
           else "%.1f" % page_facts(c[1], PG, 1440)["screens"])

    def locked_changed(c):
        if c[0] == "Before":
            return "-"
        P = props[[label[p] for p in props].index(c[0])]
        g = gates.get(P) or {}
        s = next((x["summary"] for x in g.get("gates", []) if x["gate"].startswith("1.")), "")
        m = re.match(r"(\d+)", s)
        return m.group(1) if m else "not checked"
    addrow("Protected items changed", locked_changed)

    def selfcheck(c):
        if c[0] == "Before":
            return "-"
        P = props[[label[p] for p in props].index(c[0])]
        r = rounds.get(P) or []
        if not r:
            return "not checked"
        return "%s after %d round%s" % ("Passed" if r[-1]["pass"] else "Needs work", len(r), "" if len(r) == 1 else "s")
    addrow("Self-checks", selfcheck)
    key_numbers = table([""] + ["<b>%s</b>" % e(c[0]) for c in cols], rows, "numbers")

    _last = []
    for _P in props:
        _rp = opt(R, "proposals", _P, "check", "rounds.json") or []
        if _rp:
            _last.append(_rp[-1])
    if _last and all(r.get("pass") for r in _last):
        rounds_end = "Problems were fixed and the round repeated until everything passed."
    else:
        rounds_end = ("Problems were fixed and the round repeated, up to four times. Not every check passed in the end: "
                      "what still fails, and why, is shown below and in section 6.")
    rec = summary.get("recommend")
    rec_label = label.get(rec, "Neither proposal" if rec == "neither" else None)
    ai_log = opt(R, "images", "ai-log.json") or []
    suggested = summary.get("suggested_locked_changes", [])
    not_checked = summary.get("not_checked", [])
    needs = []
    if props:
        names = [label[P] for P in props]
        needs.append("Choose %s or neither. Nothing changes on the live site until you say." %
                     (", ".join(names[:-1]) + ", " + names[-1] if len(names) > 1 else names[0]))
    if ai_log:
        needs.append("Approve or reject %d AI-edited image%s (section 6)." % (len(ai_log), "" if len(ai_log) == 1 else "s"))
    if suggested:
        needs.append("Decide on %d suggested change%s to protected items (section 6)." % (len(suggested), "" if len(suggested) == 1 else "s"))
    if not_checked:
        needs.append("Note %d thing%s that could not be checked (section 6)." % (len(not_checked), "" if len(not_checked) == 1 else "s"))

    # ---------- 1. What we found ----------
    pj = opt(B, "pages.json") or {}
    crawled = pj.get("pages", {})
    site_rows = []
    for name, path in pages:
        m, d = lh(os.path.join(B, "lighthouse-live"), name, "mobile"), lh(os.path.join(B, "lighthouse-live"), name, "desktop")
        pf = page_facts(B, name, 390)
        au = opt(B, "screens", "%s-390-audit.json" % name) or {}
        site_rows.append([e(path), fmt_int(m["scores"]["performance"]) if m else "-",
                          fmt_int(d["scores"]["performance"]) if d else "-",
                          "%.1fs" % (m["lcp_ms"] / 1000) if m and m.get("lcp_ms") else "-",
                          "%.1f" % pf["screens"] if pf else "-",
                          "%d / %d" % (len(au.get("tap_targets_under_44px", [])), len(au.get("text_under_16px", [])))
                          if au else "-"])
    ok200 = sum(1 for _, p in pages if crawled.get(p, {}).get("status") == 200)
    kw_rows = []
    for name, path in pages:
        c = crawled.get(path, {})
        kws = ", ".join(k[0] if isinstance(k, list) else str(k) for k in c.get("keywords", [])[:5])
        h1 = "; ".join(c.get("h1", [])[:1])
        kw_rows.append([e(path), e(c.get("title", "")), e(h1), e(kws)])
    tq = prot.get("top_queries", [])
    tq_html = ""
    if tq:
        tq_html = "<h4>Top searches from Search Console</h4>" + table(
            ["Search", "Clicks", "Impressions", "Position"],
            [[e(str(q.get("query", ""))), fmt_int(q.get("clicks")), fmt_int(q.get("impressions")),
              e(str(q.get("position", "")))] for q in tq[:15]])
    cit = (opt(B, "ai-citations.json") or {}).get("results", [])
    engines = {}
    for r in cit:
        en = engines.setdefault(r.get("engine", "?"), {"n": 0, "checked": 0, "cited": 0, "notes": set()})
        en["n"] += 1
        if r.get("checked"):
            en["checked"] += 1
            en["cited"] += 1 if r.get("site_cited") else 0
        elif r.get("note"):
            en["notes"].add(r["note"])
    ai_rows = [[e(k), "%d of %d" % (v["checked"], v["n"]), str(v["cited"]), e(shorten("; ".join(sorted(v["notes"])), 220))]
               for k, v in engines.items()]
    quotes = [r for r in cit if r.get("site_cited") and r.get("quoted_text")][:6]
    quote_html = "".join("<blockquote>%s<cite>%s, for “%s”%s</cite></blockquote>" % (
        e(q["quoted_text"][:300]), e(q.get("engine", "")), e(q.get("query", "")),
        " (page %s)" % e(q["page"]) if q.get("page") else "") for q in quotes)
    predicted = (opt(B, "citability.json") or {}).get("passages", [])[:5]
    pred_html = "".join("<blockquote>%s<cite>%s, score %s</cite></blockquote>" % (
        e(p["text"][:260] + ("…" if len(p["text"]) > 260 else "")), e(p["page"]), p.get("score")) for p in predicted)

    def finding_tables():
        if findings_list is None:
            md = os.path.join(R, "review", "findings.md")
            return md_render(open(md).read()) if os.path.exists(md) else "<p class='muted'>No findings file.</p>"
        out = []
        for dev in ("desktop", "mobile", "both"):
            fl = sorted([f for f in findings_list if f.get("device") == dev and f.get("impact") != "keep"],
                        key=lambda f: IMPACT_ORDER.get(f.get("impact"), 3))
            if not fl:
                continue
            out.append("<h4>%s</h4>" % DEVICE_TITLE[dev])
            out.append(table(["", "What we found", "Why it matters", "Where", "Impact"],
                             [["<a id='%s'></a><b>%s</b>" % (e(f["id"]), e(f["id"])), e(f.get("found", "")), e(f.get("why", "")),
                               e(", ".join(f["page"]) if isinstance(f.get("page"), list) else str(f.get("page", ""))),
                               "<span class='impact %s'>%s</span>" % (e(f.get("impact", "")), e(f.get("impact", "")))]
                              for f in fl], "findings"))
        keep = [f for f in findings_list if f.get("impact") == "keep"]
        if keep:
            out.append("<h4>Already good: keep it</h4>" + para_list(
                ["%s (%s)" % (f.get("found", ""), DEVICE_TITLE.get(f.get("device"), "").lower()) for f in keep]))
        return "".join(out)

    # ---------- 2. What we propose ----------
    def pair(before_png, after_png, w, width_px, cap_after):
        b, a_ = shot(before_png, width_px), shot(after_png, width_px)
        return "<div class='pair w%s'><figure><figcaption>Before</figcaption>%s</figure><figure><figcaption>%s</figcaption>%s</figure></div>" % (
            w, "<img src='%s' alt='Before at %spx'>" % (b, w) if b else "<div class='missing'>no screenshot</div>",
            e(cap_after), "<img src='%s' alt='%s at %spx'>" % (a_, e(cap_after), w) if a_ else "<div class='missing'>no screenshot</div>")

    def facts_line(P, w):
        b, a_ = page_facts(B, PG, w), page_facts(check_dir(P), PG, w)
        if not (b and a_):
            return ""
        return ("<p class='facts'>%s page at %spx: %.1f → %.1f screens to scroll, %s → %s words on show%s.</p>" % (
            e(PG.title()), w, b["screens"], a_["screens"], fmt_int(b["words_shown"]), fmt_int(a_["words_shown"]),
            ", %s more in “read more” sections" % fmt_int(a_["words_folded"]) if a_.get("words_folded") else ""))

    def change_table(chs, P=None):
        rows_ = []
        skipped = ((secs.get(P) or {}).get("skipped") or {}) if P else {}
        for c in chs:
            fx = ", ".join("<a href='#%s'>%s</a>" % (e(f), e(f)) for f in c.get("fixes", []))
            where = ", ".join(c["pages"]) if isinstance(c.get("pages"), list) else str(c.get("pages", ""))
            what = e(c.get("what", ""))
            if P and secs.get(P):
                if c.get("same_as"):
                    what += " <small class='muted'>(same as %s, pictured there)</small>" % e(c["same_as"])
                elif c.get("visible") is False:
                    what += " <small class='muted'>(behind the scenes: nothing to picture)</small>"
                elif c.get("id") in skipped or not change_pairs(P, c):
                    what += " <small class='warn'>(no picture taken)</small>"
            rows_.append(["<b>%s</b>" % e(c.get("id", "")), what, e(c.get("why", "")), fx or "-",
                          e(where or "all pages")])
        return table(["", "What we changed", "Why", "Fixes", "Where"], rows_, "changes")

    proposal_html = []
    for P in props:
        D = os.path.join(R, "proposals", P)
        c = changes[P]
        rnd = rounds[P]
        status = ("Passed every check (round %d)" % rnd[-1]["round"]) if rnd and rnd[-1]["pass"] else \
                 ("Still failing: %s" % ", ".join(rnd[-1]["failed"])) if rnd else "Not checked yet"
        head = "<h3>%s%s</h3><p class='status %s'>%s</p>" % (
            e(label[P]), " <span class='badge'>Recommended</span>" if P == rec else "",
            "pass" if rnd and rnd[-1]["pass"] else "fail", e(status))
        if not c:
            md = os.path.join(D, "CHANGES.md")
            body = md_render(open(md).read()) if os.path.exists(md) else "<p class='muted'>No changes file.</p>"
            proposal_html.append("<section class='proposal'>%s%s%s%s</section>" % (
                head, pair(os.path.join(B, "screens", "%s-1440-fold.png" % PG),
                           os.path.join(check_dir(P), "screens", "%s-1440-fold.png" % PG), 1440, 620, label[P]),
                pair(os.path.join(B, "screens", "%s-390-fold.png" % PG),
                     os.path.join(check_dir(P), "screens", "%s-390-fold.png" % PG), 390, 300, label[P]), body))
            continue
        parts = [head, "<p class='idea'>%s</p>" % e(c.get("idea", ""))]
        if c.get("built_on"):
            parts.append("<div class='callout'><p><b>Built on %s.</b> %s</p></div>" % (
                e(c.get("built_on_label") or c["built_on"]), e(c.get("kept", ""))))
        for dev in ("desktop", "mobile", "both"):
            chs = [x for x in c.get("changes", []) if x.get("device") == dev]
            if not chs and dev == "both":
                continue
            parts.append("<div class='device'><h4>%s</h4><p class='aim'>%s</p>" % (DEVICE_TITLE[dev], DEVICE_AIM[dev]))
            if secs.get(P):
                # every change people can see: Today and After pictures of that part of the page
                cards, rest = [], []
                for x in sorted(chs, key=impact_rank):
                    card = change_card(P, x) if len(cards) < MAX_CARDS and not x.get("same_as") else ""
                    (cards if card else rest).append(card or x)
                if dev in ("desktop", "mobile"):
                    parts.append(facts_line(P, 1440 if dev == "desktop" else 390))
                parts.extend(cards)
                if rest:
                    parts.append(("<h4>Also changed</h4>" if cards else "") + change_table(rest, P))
                elif not cards:
                    parts.append("<p class='muted'>No changes listed for this screen size.</p>")
                parts.append("</div>")
                continue
            if dev == "desktop":
                parts.append(pair(os.path.join(B, "screens", "%s-1440-fold.png" % PG),
                                  os.path.join(check_dir(P), "screens", "%s-1440-fold.png" % PG), 1440, 620, label[P]))
                parts.append(facts_line(P, 1440))
            elif dev == "mobile":
                parts.append(pair(os.path.join(B, "screens", "%s-390-fold.png" % PG),
                                  os.path.join(check_dir(P), "screens", "%s-390-fold.png" % PG), 390, 300, label[P]))
                parts.append(facts_line(P, 390))
            parts.append(change_table(chs) if chs else "<p class='muted'>No changes listed for this screen size.</p>")
            parts.append("</div>")
        nd = c.get("not_done", [])
        if nd:
            parts.append("<h4>Not done, and why</h4>" + table(
                ["Finding", "Why not"], [["<a href='#%s'>%s</a> %s" % (e(n.get("finding", "")), e(n.get("finding", "")),
                                          e(shorten(findings.get(n.get("finding"), {}).get("found", ""), 220))), e(n.get("why", ""))]
                                         for n in nd]))
        proposal_html.append("<section class='proposal'>%s</section>" % "".join(parts))

    # ---------- In short: what it looks like ----------
    look = []
    for item in (design or {}).get("showcase", [])[:2]:
        P, cid = item.get("proposal"), item.get("change")
        ch = next((x for x in (changes.get(P) or {}).get("changes", []) if x.get("id") == cid), None)
        card = change_card(P, ch) if ch else ""
        if card:
            look.append(card)
    if not look and props:
        P0 = rec if rec in props else props[0]
        chs = sorted((changes.get(P0) or {}).get("changes", []), key=impact_rank)
        for dev in ("desktop", "mobile"):
            for x in chs:
                if x.get("device") in (dev, "both") and not x.get("same_as"):
                    card = change_card(P0, x)
                    if card and card not in look:
                        look.append(card)
                        break
    look_html = ("<h4>What it looks like</h4><p class='muted'><small>Today on the left, the proposal on the right. "
                 "Every change people can see is pictured like this in section 3.</small></p>" + "".join(look)) if look else ""

    # ---------- 2. The design ----------
    def thumb(f):
        if not f:
            return None
        cands = [f] if os.path.isabs(f) else [os.path.join(R, f)] + [os.path.join(R, "proposals", P, f) for P in props] + \
            ([os.path.join(scope["project"], f)] if scope.get("project") else [])
        for p in cands:
            if os.path.exists(p) and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff")):
                return shot(p, 240)
        return None

    def glance_row(cap, dirpath, w, view_h, tile_px, max_tiles):
        uris, left = screen_tiles(os.path.join(dirpath, "screens", "%s-%s-full.png" % (PG, w)), view_h, tile_px, max_tiles)
        pf = page_facts(dirpath, PG, w)
        n = " · %.1f screens to scroll, %s words on show" % (pf["screens"], fmt_int(pf["words_shown"])) if pf else ""
        if not uris:
            return "<div class='glance'><p class='glabel'><b>%s</b>%s</p><p class='missing'>no whole-page screenshot</p></div>" % (e(cap), e(n))
        more = "<span class='more'>+%d more</span>" % left if left else ""
        return "<div class='glance'><p class='glabel'><b>%s</b>%s</p><div class='tiles w%s'>%s%s</div></div>" % (
            e(cap), e(n), w, "".join("<img src='%s' alt=''>" % u for u in uris), more)

    glance = []
    for w, word, view_h, tile_px, max_tiles in (("1440", "On desktop computers", 900, 168, 16), ("390", "On phones", 844, 66, 30)):
        glance.append("<h4>%s</h4>" % word + glance_row("Today", B, w, view_h, tile_px, max_tiles) +
                      "".join(glance_row(label[P], check_dir(P), w, view_h, tile_px, max_tiles) for P in props))
    glance_html = ("<h3>The %s page at a glance</h3><p>Each small picture is one screen, in the order a visitor scrolls: "
                   "left to right, then the next row. Fewer pictures means less to scroll; you can see where the photos "
                   "and the text sit. The words are too small to read here: the pictures in section 3 show each part up close.</p>"
                   % e(PG if PG != "home" else "home")) + "".join(glance)

    ideas = opt(R, "review", "ideas.json") or []
    ideas_html = ""
    if ideas:
        built = {}
        for P in props:
            for x in (opt(R, "proposals", P, "changes.json") or {}).get("changes", []):
                v = x.get("idea")
                # one id, a list, or a comma string ("CO6, CO8")
                for i in (v if isinstance(v, list) else str(v or "").split(",")):
                    if str(i).strip():
                        built.setdefault(str(i).strip(), []).append(x.get("id", ""))
        rows = []
        for x in sorted(ideas, key=lambda x: (not x.get("picked"), str(x.get("desk", "")))):
            b = built.get(str(x.get("id")))
            status = ("<span class='kind real'>Built: %s</span>" % e(", ".join(b)) if b else
                      "<span class='kind ai'>Picked</span>" if x.get("picked") else "<small class='muted'>Not now</small>")
            rows.append(["<b>%s</b>" % e(x.get("id", "")),
                         e(x.get("idea", "")) + "<br><small class='muted'>%s · %s%s</small>" % (
                             e(x.get("desk", "")), e(x.get("page", "")),
                             " · needs %s" % e(x["needs"]) if x.get("needs") and x.get("needs") != "nothing new" else ""),
                         status, e(x.get("why", ""))])
        n_pick = sum(1 for x in ideas if x.get("picked"))
        ideas_html = ("<h3>Ideas the team came up with</h3><p>%d ideas from %d experts; %d picked. "
                      "Picked ideas come first, with the change that built each one.</p>" % (
                          len(ideas), len({str(x.get('desk', '')) for x in ideas}), n_pick) +
                      table(["", "Idea", "Status", "Why"], rows))

    if design:
        d = design
        swatch = "".join("<div class='sw'><span style='background:%s'></span><div><b>%s</b><br><small>%s · %s</small></div></div>" % (
            c.get("hex") if HEX.match(str(c.get("hex", ""))) else "#fff", e(c.get("name", "")), e(c.get("hex", "")), e(c.get("use", "")))
            for c in d.get("colours", []))
        pic_rows = []
        for x in d.get("pictures", []):
            kname, kcls = KIND.get(x.get("kind"), (x.get("kind") or "", ""))
            th = thumb(x.get("file"))
            pic_rows.append(["<img class='thumb' src='%s' alt=''>" % th if th else "<small class='muted'>%s</small>" % e(
                                 os.path.basename(x.get("file") or "") or "no photo yet"),
                             "<b>%s</b><br><small>%s</small>" % (e(x.get("page", "")), e(x.get("where", ""))),
                             e(x.get("source", "")) + ("<br><small>%s</small>" % e(x["note"]) if x.get("note") else ""),
                             "<span class='kind %s'>%s</span>" % (kcls, e(kname)),
                             e(", ".join(label.get(p, p) for p in x.get("proposals", [])) or "-")])
        design_html = (
            "<h3>How it looks today</h3><p>%s</p>" % e(d.get("today", "")) +
            "<h3>The direction</h3><div class='callout direction'><ul>%s</ul></div>" % "".join(
                "<li>%s</li>" % e(t) for t in d.get("direction", [])) +
            "<div class='twocol'><div class='callout'><h4>On desktop computers</h4><p>%s</p></div>"
            "<div class='callout'><h4>On phones and iPads</h4><p>%s</p></div></div>" % (e(d.get("desktop", "")), e(d.get("mobile", ""))) +
            ("<h4>Colours</h4><div class='swatches'>%s</div>" % swatch if swatch else "") +
            ("<h4>Type</h4><p>%s</p>" % e(d["fonts"]) if d.get("fonts") else "") +
            ("<h4>Photo style</h4><p>%s</p>" % e(d["photo_style"]) if d.get("photo_style") else "") +
            ("<h4>Signature element</h4><div class='callout'><p>%s</p></div>" % e(d["signature"]) if d.get("signature") else "") +
            ideas_html +
            "<h3>Pictures</h3><p>Where each picture goes, where it comes from, and which need your OK.</p>" +
            (table(["", "Where", "Source", "Status", "In"], pic_rows) or "<p class='muted'>No new pictures.</p>") +
            glance_html)
    else:
        design_html = ("<p class='missing'>No design direction was written (review/design.json is missing), so this "
                       "section only shows the pages at a glance.</p>" + glance_html)

    # ---------- 3. Protected ----------
    pp = prot.get("pages", {})
    n_locked = sum(len(p.get("locked_text", [])) for p in pp.values())
    prot_rows = []
    for P in props:
        g = gates.get(P) or {}
        gl = {x["gate"][:2]: x for x in g.get("gates", [])}
        prot_rows.append([e(label[P]),
                          "%s: %s" % (gl["1."]["status"], e(gl["1."]["summary"])) if "1." in gl else "not checked",
                          "%s: %s" % (gl["4."]["status"], e(gl["4."]["summary"])) if "4." in gl else "not checked"])

    # ---------- 4. Self-checks ----------
    round_html = []
    for P in props:
        rr = rounds[P]
        if not rr:
            round_html.append("<h4>%s</h4><p class='muted'>No numbered rounds recorded.</p>" % e(label[P]))
            continue
        round_html.append("<h4>%s</h4>" % e(label[P]) + table(
            ["Round", "Result", "What failed", "Fresh-eyes reviewer", "Lighthouse runs"],
            [[str(r["round"]), "<span class='%s'>%s</span>" % ("pass" if r["pass"] else "fail", "Pass" if r["pass"] else "Needs work"),
              e(", ".join(r["failed"]) or "nothing"), e(r.get("review", "")),
              e(", ".join(str(x) for x in r.get("lighthouse_runs", [])) or "-")] for r in rr]))
    gate_names = []
    for P in props:
        for x in (gates.get(P) or {}).get("gates", []):
            if x["gate"] not in gate_names:
                gate_names.append(x["gate"])
    gate_rows = []
    for gname in gate_names:
        row = [e(gname)]
        for P in props:
            x = next((y for y in (gates.get(P) or {}).get("gates", []) if y["gate"] == gname), None)
            row.append("<span class='%s'>%s</span><br><small>%s</small>" % (
                x["status"].lower().replace("/", ""), x["status"], e(x["summary"])) if x else "-")
        gate_rows.append(row)
    audit = opt(R, "check", "audit.json")
    audit_html = "<p class='muted'>The final audit has not been run.</p>"
    if audit:
        items = audit.get("items", [])
        bad = [i for i in items if i["level"] != "PASS"]
        audit_html = "<p><b>Final audit: %s</b>, %d checks, %d failed, %d warnings.</p>%s" % (
            "passed" if audit.get("pass") else "needs work", len(items),
            sum(1 for i in items if i["level"] == "FAIL"), sum(1 for i in items if i["level"] == "WARN"),
            para_list(["%s: %s (%s)" % (i["level"], i["text"], i["area"]) for i in bad]) if bad else "")
    ar = os.path.join(R, "check", "audit-review.md")
    if os.path.exists(ar):
        t = open(ar).read()
        v = "PASS" if "VERDICT: PASS" in t.upper() else "NEEDS WORK" if "VERDICT: NEEDS WORK" in t.upper() else "no verdict"
        audit_html += "<p><b>Independent check of this report against the evidence: %s.</b> Notes in check/audit-review.md.</p>" % v

    # ---------- 5. Decisions ----------
    img_rows = []
    for x in ai_log:
        th = shot(x.get("output", ""), 220) if x.get("output") else None
        img_rows.append(["<img class='thumb' src='%s' alt='AI-edited image'>" % th if th else e(x.get("output", "")),
                        e(x.get("input", "")), e(x.get("model", "")), e(x.get("prompt", "")[:300]), e(x.get("status", ""))])
    sug_rows = [[e(s.get("page", "")), e(s.get("field", "")), e(s.get("now", "")), e(s.get("suggest", "")), e(s.get("why", ""))]
                for s in suggested]

    started = scope.get("started", "")
    files = [("Side-by-side screenshots", "handover/compare.html"), ("Findings", "review/findings.json"),
             ("What is protected", "baseline/protect.json"), ("Before report", "baseline/report.md"),
             ("Backups", "backup/"), ("Run log", "RUN.md")] + \
            [("%s changes" % label[P], "proposals/%s/" % P) for P in props]
    logo = ""
    if a.logo and os.path.exists(a.logo):
        logo = "<img class='logo' src='%s' alt=''>" % img_data(a.logo, 360)

    doc = """<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Site refine report: {domain}</title>
<style>{css}</style></head><body><main>
<header>{logo}<h1>Site refine report: {domain}</h1>
<p class="sub">{business}{started}. Nothing has been deployed: both proposals were built and checked on this computer only.</p></header>

<h2 class="first">In short</h2>
<div class="callout"><p>{headline}</p>{recommend}</div>
<h4>What we need from you</h4>{needs}
{look}
<h4>The main numbers</h4>{key_numbers}<p class="muted"><small>{speed_note} Phone means a 390px-wide iPhone screen; desktop is 1440px.</small></p>

<h2>1. What we found</h2>
<h3>The site today</h3>
<p>{n_pages} pages were checked ({ok200} returned OK). Scores are Google Lighthouse, the same test PageSpeed Insights uses: 90 and above is good.</p>
{site_table}
<h3>What it is found for</h3>
<p>{ranking_source}</p>{tq_html}{kw_table}
<h3>In AI answers</h3>
<p>We set out to ask ChatGPT, Google, Gemini and Perplexity the questions a customer would ask, and note when they quoted or cited this site. Not every tool could be reached: the table shows how many questions each one was actually asked, and why the rest were not. AI answers change from day to day, so this is a snapshot.</p>
{ai_table}{quotes}
<h4>Passages most likely to be quoted (our prediction)</h4>{predicted}
<h3>What could work better</h3>
<p>Our expert review looked at desktop and phones separately, because people use them differently. Each finding says why it matters to a visitor.</p>
{finding_tables}

<h2>2. The design</h2>
{design}

<h2>3. What we propose</h2>
<p>Two versions, each with its own desktop and phone changes. Same pages, same web addresses, same words that rank; only the design, layout and presentation change. Each change people can see is shown as a picture of that part of the page today and after, with the reason and the finding it fixes.</p>
{proposals}

<h2>4. What stays protected</h2>
<p>These things help the site rank in Google and get quoted by AI tools, so neither proposal changes them: web addresses, page titles and descriptions, main headings, structured data, image descriptions, internal links, and {n_locked} passages kept word for word across {n_prot} pages. On phones some longer text is folded into “read more” sections, but it stays on the page for Google.</p>
{prot_table}

<h2>5. How it checked itself</h2>
<p>Each proposal went through repeated check rounds. In every round it measured every page in scope again (speed, screenshots at phone, iPad and desktop sizes, protected text, phone tap and text sizes), and a fresh reviewer who had not seen our reasoning judged the screenshots. {rounds_end}</p>
{rounds}
<h4>Final results, gate by gate</h4>{gate_table}
<h4>Final audit</h4>{audit}

<h2>6. Decisions for you</h2>
<h4>AI-edited images waiting for your approval</h4>{ai_images}
<h4>Suggested changes to protected items</h4><p class="muted">Not made. Each needs your yes.</p>{sug}
<h4>Decisions made during the run</h4>{decisions}
<h4>Could not check</h4>{not_checked}

<h2>Files</h2><p>All under <code>{root}</code>.</p>{files}
</main></body></html>"""
    out = doc.format(
        css=CSS.replace("%ACCENT%", e(a.accent)), domain=e(domain), logo=logo,
        business=e(scope.get("business", "")) + (", " if scope.get("business") else ""),
        started="run started %s" % e(started) if started else datetime.date.today().strftime("%-d %B %Y"),
        headline=e(summary.get("headline", "")) or "<span class='muted'>No summary written yet (handover/summary.json).</span>",
        recommend=("<p><b>We recommend %s.</b> %s</p>" % (e(rec_label), e(summary.get("recommend_why", "")))) if rec_label else "",
        key_numbers=key_numbers, speed_note=e(speed_note), needs=para_list(needs), look=look_html, design=design_html,
        n_pages=len(pages), ok200=ok200,
        site_table=table(["Page", "Phone speed", "Desktop speed", "Phone: main content in", "Phone: screens", "Phone: small buttons / text"], site_rows),
        ranking_source=(lambda t: e(t[:1].upper() + t[1:]))(prot.get("ranking_source", "Rankings: not recorded.")
                                                            .replace("search console", "Search Console")),
        tq_html=tq_html, kw_table="<h4>What each page is about (from its own words)</h4>" + table(["Page", "Title", "Main heading", "Main phrases"], kw_rows),
        ai_table=table(["AI tool", "Questions checked", "Times it cited this site", "Why some were not checked"], ai_rows) or "<p class='muted'>No AI checks recorded.</p>",
        quotes=("<h4>What they quoted</h4>" + quote_html) if quote_html else "",
        predicted=pred_html or "<p class='muted'>No predictions recorded.</p>",
        finding_tables=finding_tables(), proposals="".join(proposal_html) or "<p class='muted'>No proposals yet.</p>",
        n_locked=fmt_int(n_locked), n_prot=len(pp),
        prot_table=table(["Proposal", "Protected items", "Protected text still visible"], prot_rows),
        rounds="".join(round_html), gate_table=table(["Gate"] + [e(label[P]) for P in props], gate_rows),
        audit=audit_html,
        ai_images=table(["New image", "From", "Model", "Prompt", "Status"], img_rows) or "<p class='muted'>None.</p>",
        sug=table(["Page", "What", "Now", "Suggestion", "Why"], sug_rows) or "<p class='muted'>None.</p>",
        rounds_end=rounds_end,
        decisions=para_list(summary.get("decisions", [])), not_checked=para_list(not_checked),
        root=e(os.path.abspath(R)),
        files=table(["What", "Where"], [[e(n), "<code>%s</code>" % e(p)] for n, p in files]))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w").write(out)
    print("Report: %s (%d KB)" % (a.out, os.path.getsize(a.out) / 1024))

    if a.pdf:
        print_pdf(a.out)

if __name__ == "__main__":
    main()
