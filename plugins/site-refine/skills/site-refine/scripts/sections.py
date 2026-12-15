#!/usr/bin/env python3
"""sections.py - before and after pictures of every part of the page a proposal changes.

For each change in proposals/<P>/changes.json that can be seen, it takes a picture of the
changed part of the page on today's site (the unchanged local copy) and on the proposal,
at 1440 wide for desktop changes and 390 wide for phone changes (both for "both"). The
hand-over report shows each change as these two pictures side by side.

  python3 sections.py --root site-refine --proposal a-polish \
      --before http://localhost:4173 --after http://localhost:4174 [--block-external]

Fields it reads from each change in changes.json:
  section         the changed part in the proposal: "heading:Words in its heading" (the
                  section around that heading; best, as headings are locked and so match
                  today's page too) or a CSS selector such as "#about". Needed for every
                  change people can see.
  before_section  selector of the same part on today's page, if it differs. For a new part,
                  the part it sits next to (so the user sees what is there today), or null for
                  "not on the page today".
  shot_page       which page to picture when the change is on many pages (default: the first
                  page listed in "pages", or "/").
  visible         false for changes nobody can see (stylesheet tidying, image sizes, alt text):
                  listed in the report without pictures.
  same_as         id of the identical change in another proposal (e.g. "A1"): no new pictures.
  widths          picture widths if not the usual ones, e.g. [820] for a change seen only on iPads.

Writes proposals/<P>/check/sections/{before,after}/<page>-<width>-sec-<id>.png and
proposals/<P>/check/sections.json. Exits 1 if any change that can be seen has no picture.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = {1440: "1440x900", 820: "820x1180", 390: "390x844"}
WIDTHS = {"desktop": [1440], "mobile": [390], "both": [1440, 390]}


def load(p):
    with open(p) as f:
        return json.load(f)


def page_name(path, by_path):
    if path in by_path:
        return by_path[path]
    slug = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")
    return slug or "home"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--proposal", required=True)
    ap.add_argument("--before", required=True, help="base URL of today's site served locally (the unchanged copy)")
    ap.add_argument("--after", required=True, help="base URL of the proposal's preview")
    ap.add_argument("--block-external", action="store_true", help="stop requests to other hosts (analytics etc.)")
    ap.add_argument("--only", help="comma-separated change ids to (re)take")
    a = ap.parse_args()
    R, P = a.root, a.proposal
    scope = load(os.path.join(R, "scope.json")) if os.path.exists(os.path.join(R, "scope.json")) else {}
    by_path = {v: k for k, v in (scope.get("pages") or {}).items()}
    cj = os.path.join(R, "proposals", P, "changes.json")
    changes = load(cj).get("changes", [])
    only = set(a.only.split(",")) if a.only else None
    out_dir = os.path.join(R, "proposals", P, "check", "sections")
    sj = os.path.join(R, "proposals", P, "check", "sections.json")
    old = load(sj) if (only and os.path.exists(sj)) else {}
    result = {"proposal": P, "before_url": a.before, "after_url": a.after,
              "time": datetime.datetime.now().isoformat(timespec="seconds"),
              "changes": dict(old.get("changes", {})), "skipped": dict(old.get("skipped", {}))}
    plan = {}     # (side, path) -> {"widths": set, "list": [...]}
    problems = []
    for c in changes:
        cid = c.get("id")
        if not cid or (only and cid not in only):
            continue
        result["changes"].pop(cid, None)
        result["skipped"].pop(cid, None)
        if c.get("visible") is False:
            result["skipped"][cid] = "behind the scenes (visible: false)"
            continue
        if c.get("same_as"):
            result["skipped"][cid] = "same as %s" % c["same_as"]
            continue
        sel = c.get("section")
        if not sel:
            result["skipped"][cid] = "no section selector in changes.json"
            problems.append("%s: no \"section\" selector (or mark it \"visible\": false)" % cid)
            continue
        pages = c.get("pages") if isinstance(c.get("pages"), list) else []
        path = c.get("shot_page") or next((p for p in pages if str(p).startswith("/")), "/")
        name = page_name(path, by_path)
        widths = [int(w) for w in c.get("widths") or WIDTHS.get(c.get("device"), [1440, 390])]
        before_sel = c["before_section"] if "before_section" in c else sel
        entry = {"page": path, "name": name, "section": sel, "before_section": before_sel,
                 "device": c.get("device"), "want": widths, "widths": {}}
        result["changes"][cid] = entry
        for side, s in (("before", before_sel), ("after", sel)):
            if not s:
                continue
            slot = plan.setdefault((side, path), {"name": name, "widths": set(), "list": []})
            slot["widths"].update(widths)
            slot["list"].append({"id": cid, "selector": s, "widths": widths})

    for (side, path), slot in sorted(plan.items()):
        d = os.path.join(out_dir, side)
        os.makedirs(d, exist_ok=True)
        spec = os.path.join(d, "spec-%s.json" % slot["name"])
        json.dump(slot["list"], open(spec, "w"), indent=1)
        base = a.before if side == "before" else a.after
        url = base.rstrip("/") + path
        cmd = ["node", os.path.join(HERE, "screens.mjs"), "--url", url, "--out", d, "--name", slot["name"],
               "--sizes", ",".join(SIZES[w] for w in sorted(slot["widths"], reverse=True)),
               "--sections", spec, "--sections-only"] + (["--block-external"] if a.block_external else [])
        print("%s %s" % (side.capitalize(), url))
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        sys.stdout.write(r.stdout)
        if r.returncode != 0:
            problems.append("%s %s: screens.mjs failed: %s" % (side, url, (r.stderr or "").strip()[:300]))

    # gather what was saved
    for cid, entry in result["changes"].items():
        if only and cid not in only:
            continue
        for w in entry.get("want") or WIDTHS.get(entry["device"], [1440, 390]):
            slot = {}
            for side in ("before", "after"):
                if side == "before" and not entry["before_section"]:
                    slot["before"] = None
                    slot["before_note"] = "new: not on the page today"
                    continue
                info = os.path.join(out_dir, side, "%s-%d-sections.json" % (entry["name"], w))
                rec = (load(info).get("sections", {}).get(cid) if os.path.exists(info) else None) or {}
                f = rec.get("file")
                slot[side] = os.path.relpath(os.path.join(out_dir, side, f), R) if f else None
                if f and rec.get("cut"):
                    slot[side + "_cut"] = True
                if not f:
                    why = ("selector not found" if not rec.get("found") else "not shown at this width") if rec else "not taken"
                    slot[side + "_note"] = why
                    if side == "after":
                        problems.append("%s at %dpx: no After picture (%s, %s)" % (cid, w, entry["section"], why))
                    else:
                        problems.append("%s at %dpx: no Before picture (%s, %s); set before_section to the part "
                                        "it replaces or sits next to, or null if it is new" % (cid, w, entry["before_section"], why))
            entry["widths"][str(w)] = slot

    result["problems"] = problems
    json.dump(result, open(sj, "w"), indent=1)
    n = sum(1 for x in result["changes"].values() for s in x["widths"].values() if s.get("after"))
    print("Saved %d After pictures for %d changes; %d skipped (no picture needed). %s"
          % (n, len(result["changes"]), len(result["skipped"]), sj))
    for p in problems:
        print("PROBLEM " + p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
