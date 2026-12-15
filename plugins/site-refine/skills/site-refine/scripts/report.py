#!/usr/bin/env python3
"""report.py - build the hand-over page: Before, Proposal A and Proposal B side by side.

One self-contained HTML file (screenshots embedded as small WebP images, so it can be
sent to a phone or opened anywhere). Shows the fold screenshots at phone, tablet and
desktop widths, full pages on request, Lighthouse scores before and after, the gate
results, what changed, and the AI-enhanced images waiting for approval.

  python3 report.py --root site-refine --page home --out site-refine/handover/compare.html

Reads (under --root): baseline/screens, baseline/lighthouse-live and -local,
proposals/*/check/{screens,lighthouse,gates.json}, proposals/*/CHANGES.md,
images/ai-log.json, baseline/protect.json.
"""
import argparse
import base64
import glob
import html
import json
import os
import shutil
import subprocess
import tempfile

WIDTHS = [("390", "iPhone"), ("820", "iPad"), ("1440", "Desktop")]


def img_data(png, width_px, quality=68):
    """PNG -> small WebP data URI (cwebp), or PNG data URI if cwebp is missing."""
    if not os.path.exists(png):
        return None
    if shutil.which("cwebp"):
        tmp = tempfile.NamedTemporaryFile(suffix=".webp", delete=False).name
        r = subprocess.run(["cwebp", "-quiet", "-q", str(quality), "-resize", str(width_px), "0", png, "-o", tmp])
        if r.returncode == 0:
            data = open(tmp, "rb").read()
            os.unlink(tmp)  # our own temp file
            return "data:image/webp;base64," + base64.b64encode(data).decode()
    return "data:image/png;base64," + base64.b64encode(open(png, "rb").read()).decode()


def scores(dirpath, page, form):
    p = os.path.join(dirpath, "%s-%s.summary.json" % (page, form))
    return json.load(open(p)) if os.path.exists(p) else None


def md_to_html(md):
    out, in_list = [], False
    for line in md.splitlines():
        if line.startswith("- "):
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append("<li>%s</li>" % html.escape(line[2:]))
            continue
        if in_list:
            out.append("</ul>"); in_list = False
        if line.startswith("#"):
            out.append("<h4>%s</h4>" % html.escape(line.lstrip("# ")))
        elif line.strip():
            out.append("<p>%s</p>" % html.escape(line))
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--page", default="home", help="screenshot name to show (default home)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", help="heading for the page")
    ap.add_argument("--no-full", action="store_true", help="leave out the whole-page screenshots (smaller file)")
    a = ap.parse_args()
    R = a.root
    prot = json.load(open(os.path.join(R, "baseline", "protect.json")))
    site = prot.get("site_host", "")
    columns = [("Before", os.path.join(R, "baseline"), None)]
    for d in sorted(glob.glob(os.path.join(R, "proposals", "*"))):
        name = os.path.basename(d)
        if os.path.isdir(d) and name not in ("base", "baseline", "current") and (
                os.path.exists(os.path.join(d, "changes.json")) or os.path.exists(os.path.join(d, "CHANGES.md"))):
            label = {"a-polish": "A: Polish", "b-lift": "B: Lift"}.get(name, name)
            columns.append((label, os.path.join(d, "check"), d))

    def shots_dir(c):
        return os.path.join(c[1], "screens")

    # scores table
    rows = []
    for form in ("mobile", "desktop"):
        for metric, key, fmt in (("Performance", "performance", "%d"), ("Accessibility", "accessibility", "%d"),
                                 ("Best practices", "best-practices", "%d"), ("SEO", "seo", "%d"),
                                 ("LCP", "lcp_ms", "%.1fs"), ("CLS", "cls", "%.3f"),
                                 ("Blocking time", "tbt_ms", "%d ms"), ("Page weight", "total_bytes", "%d KB")):
            cells = []
            for label, d, _ in columns:
                cand = [os.path.join(d, "lighthouse")] if label != "Before" else \
                    [os.path.join(d, "lighthouse-local"), os.path.join(d, "lighthouse-live")]
                s = next((scores(x, a.page, form) for x in cand if scores(x, a.page, form)), None)
                if not s:
                    cells.append("-"); continue
                v = s["scores"][key] if key in s["scores"] else s.get(key)
                if v is None:
                    cells.append("-"); continue
                if key == "lcp_ms":
                    v = v / 1000
                if key == "total_bytes":
                    v = v / 1024
                cells.append(fmt % v)
            rows.append("<tr><th>%s %s</th>%s</tr>" % (form.title(), metric, "".join("<td>%s</td>" % c for c in cells)))

    # gates
    gate_html = []
    for label, d, pdir in columns[1:]:
        gp = os.path.join(d, "gates.json")
        if os.path.exists(gp):
            g = json.load(open(gp))
            items = "".join("<li class='%s'>%s: %s</li>" % (x["status"].lower(), html.escape(x["gate"]), x["status"])
                            for x in g["gates"])
            gate_html.append("<div class='card'><h3>%s: %s</h3><ul>%s</ul></div>"
                             % (html.escape(label), "PASS" if g["pass"] else "NEEDS WORK", items))
    # screenshots
    shot_sections = []
    for w, dev in WIDTHS:
        figs = []
        for c in columns:
            fold = img_data(os.path.join(shots_dir(c), "%s-%s-fold.png" % (a.page, w)), 320 if w == "390" else 560)
            full = None if a.no_full else img_data(os.path.join(shots_dir(c), "%s-%s-full.png" % (a.page, w)),
                                                   260 if w == "390" else 420, quality=55)
            if not fold:
                figs.append("<figure><figcaption>%s</figcaption><div class='missing'>no screenshot</div></figure>" % c[0])
                continue
            extra = ("<details><summary>Whole page</summary><img src='%s' alt='%s whole page at %spx'></details>"
                     % (full, html.escape(c[0]), w)) if full else ""
            figs.append("<figure><figcaption>%s</figcaption><img src='%s' alt='%s at %spx'>%s</figure>"
                        % (html.escape(c[0]), fold, html.escape(c[0]), w, extra))
        shot_sections.append("<section><h2>%s (%spx wide)</h2><div class='row w%s'>%s</div></section>"
                             % (dev, w, w, "".join(figs)))
    # what changed
    changes = []
    for label, d, pdir in columns[1:]:
        p = os.path.join(pdir, "CHANGES.md")
        if os.path.exists(p):
            changes.append("<div class='card'><h3>%s</h3>%s</div>" % (html.escape(label), md_to_html(open(p).read())))
    # AI images to approve
    ai = []
    log = os.path.join(R, "images", "ai-log.json")
    if os.path.exists(log):
        for e in json.load(open(log)):
            ai.append("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % tuple(
                html.escape(str(e.get(k, ""))) for k in ("output", "input", "model", "prompt")))
    title = a.title or "Site refine: %s" % site
    doc = """<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%(t)s</title>
<style>
body{font:16px/1.5 system-ui,-apple-system,sans-serif;margin:0;color:#1d1d1f;background:#f5f5f7}
header,section,.wrap{max-width:1500px;margin:0 auto;padding:16px 20px}
h1{font-size:28px;margin:8px 0}h2{font-size:20px;margin:24px 0 8px}
table{border-collapse:collapse;background:#fff;width:100%%;font-size:14px}th,td{padding:6px 10px;border-bottom:1px solid #e5e5ea;text-align:left}
.row{display:grid;gap:16px;grid-template-columns:repeat(%(n)d,1fr)}figure{margin:0;background:#fff;border-radius:12px;padding:10px}
figure img{width:100%%;height:auto;border:1px solid #e5e5ea;border-radius:6px}figcaption{font-weight:600;margin-bottom:6px}
.row.w390{grid-template-columns:repeat(%(n)d,minmax(0,300px))}
.cards{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}.card{background:#fff;border-radius:12px;padding:12px 16px}
li.pass{color:#1a7f37}li.fail{color:#c62828}.missing{padding:40px;text-align:center;color:#888}
details summary{cursor:pointer;color:#06c;margin:6px 0}
@media(max-width:700px){.row,.row.w390{grid-template-columns:1fr}}
</style></head><body>
<header><h1>%(t)s</h1><p>Before and two proposals, built and checked locally. Nothing has been deployed.</p></header>
<section><h2>Scores (%(page)s page)</h2><table><tr><th></th>%(heads)s</tr>%(rows)s</table></section>
<section><h2>Checks</h2><div class="cards">%(gates)s</div></section>
%(shots)s
<section><h2>What changed</h2><div class="cards">%(changes)s</div></section>
<section><h2>AI-enhanced images waiting for approval</h2>%(ai)s</section>
</body></html>""" % {
        "t": html.escape(title), "n": len(columns), "page": html.escape(a.page),
        "heads": "".join("<th>%s</th>" % html.escape(c[0]) for c in columns),
        "rows": "".join(rows), "gates": "".join(gate_html) or "<p>No gate results yet.</p>",
        "shots": "".join(shot_sections), "changes": "".join(changes) or "<p>No CHANGES.md yet.</p>",
        "ai": ("<table><tr><th>New image</th><th>From</th><th>Model</th><th>Prompt</th></tr>%s</table>" % "".join(ai))
        if ai else "<p>None.</p>",
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w").write(doc)
    print("Hand-over page: %s (%d KB)" % (a.out, os.path.getsize(a.out) / 1024))


if __name__ == "__main__":
    main()
