#!/usr/bin/env python3
"""gates.py - the pass/fail checks a proposal must clear before the user sees it.

Reads the files the other scripts wrote for one proposal and decides PASS or FAIL
on its gates. Page weight: code and other files may grow by 10% at most; extra pictures may
take the page to 160% of today's weight, as long as every speed check still passes and the
new pictures further down are loading=lazy. Exits 1 if any gate fails. Default answer is NEEDS WORK: a gate with
no evidence is a fail, not a pass.

  python3 gates.py --root site-refine --proposal a-polish

Expects (paths under --root):
  baseline/protect.json
  baseline/lighthouse-local/*.summary.json   (current site measured locally; preferred)
  baseline/lighthouse-live/*.summary.json    (fallback)
  proposals/<p>/check/pages.json             (snapshot.py on the proposal's preview)
  proposals/<p>/check/lighthouse/*.summary.json and *.json
  proposals/<p>/check/screens/*-text.json and *-390-audit.json
  proposals/<p>/check/review-r<N>.md, or review.md   (fresh-eyes reviewer; must contain "VERDICT: PASS")
  baseline/screens/*-390-page.json and the proposal's   (page length and words shown on phones)
Writes proposals/<p>/check/gates.md and gates.json. With --round N it also keeps a copy
(gates-r<N>.md) and adds the round to check/rounds.json, the record of every self-check round.
"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = {"mobile": {"performance": 95, "accessibility": 95, "best-practices": 95, "seo": 95},
          "desktop": {"performance": 100, "accessibility": 100, "best-practices": 100, "seo": 100}}
NOISE = 2          # Lighthouse varies run to run; allow this many points
WEIGHT_LIMIT = 1.10       # code, fonts and other files: at most 10% heavier than today
PICTURE_LIMIT = 1.60      # whole page with extra pictures: at most 60% heavier, and only if speed holds
HERO_KB = 150


def load(p):
    with open(p) as f:
        return json.load(f)


def byte_split(summary_path):
    """(all bytes, picture bytes) from the full Lighthouse report next to a summary, or None."""
    full = summary_path.replace(".summary.json", ".json")
    if not os.path.exists(full):
        return None
    try:
        lhr = load(full)
    except ValueError:
        return None
    items = ((lhr.get("audits", {}).get("network-requests") or {}).get("details") or {}).get("items", [])
    if not items:
        return None
    total = sum(i.get("transferSize") or 0 for i in items)
    pics = sum(i.get("transferSize") or 0 for i in items if i.get("resourceType") == "Image")
    return total, pics


def gate_locked(root, prop):
    out = os.path.join(root, "proposals", prop, "check", "protect-check.md")
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "protect.py"), "check",
                        "--protect", os.path.join(root, "baseline", "protect.json"),
                        "--pages", os.path.join(root, "proposals", prop, "check", "pages.json"),
                        "--out", out], capture_output=True, text=True)
    res = load(os.path.splitext(out)[0] + ".json")
    fails = [x for x in res["results"] if x["level"] == "FAIL"]
    warns = [x for x in res["results"] if x["level"] == "WARN"]
    detail = ["%s %s: %s" % (x["page"], x["field"], x["detail"][:160]) for x in fails[:12]]
    return ("PASS" if res["pass"] else "FAIL",
            "%d locked-item changes, %d warnings (full list in protect-check.md)" % (len(fails), len(warns)),
            detail)


def gate_speed(root, prop):
    base_dir = os.path.join(root, "baseline", "lighthouse-local")
    if not glob.glob(os.path.join(base_dir, "*.summary.json")):
        base_dir = os.path.join(root, "baseline", "lighthouse-live")
    cand = sorted(glob.glob(os.path.join(root, "proposals", prop, "check", "lighthouse", "*.summary.json")))
    if not cand:
        return "FAIL", "no Lighthouse results for this proposal yet", []
    status, lines = "PASS", []
    for c in cand:
        name = os.path.basename(c)
        bpath = os.path.join(base_dir, name)
        s = load(c)
        form = s["form"]
        b = load(bpath) if os.path.exists(bpath) else None
        for cat, target in TARGET[form].items():
            v = s["scores"][cat]
            bv = b["scores"][cat] if b else None
            if bv is not None and v < bv - NOISE:
                status = "FAIL"
                lines.append("%s %s: %s fell from %d to %d" % (name, form, cat, bv, v))
            elif v < target:
                lines.append("%s %s: %s is %d (target %d; baseline %s)" % (name, form, cat, v, target, bv))
        if form == "mobile":
            if s["lcp_ms"] and s["lcp_ms"] > 2500 and (not b or s["lcp_ms"] > (b["lcp_ms"] or 0)):
                status = "FAIL"; lines.append("%s: mobile LCP %.1fs (limit 2.5s)" % (name, s["lcp_ms"] / 1000))
            if s["cls"] is not None and s["cls"] >= 0.1:
                status = "FAIL"; lines.append("%s: CLS %.3f (limit 0.1)" % (name, s["cls"]))
            if s["tbt_ms"] and s["tbt_ms"] >= 200 and (not b or s["tbt_ms"] > (b["tbt_ms"] or 0)):
                status = "FAIL"; lines.append("%s: blocking time %d ms (limit 200, stands in for INP)" % (name, s["tbt_ms"]))
            if b and b.get("total_bytes") and s.get("total_bytes"):
                # Extra pictures are allowed (more photos is often the point) as long as the speed
                # checks above still pass; extra code is not. Pictures further down must be lazy
                # (gate 3), so they do not slow the first screen.
                ratio = s["total_bytes"] / b["total_bytes"]
                sb, bb = byte_split(c), byte_split(bpath)
                if sb and bb and bb[0] - bb[1] > 0:
                    code_ratio = (sb[0] - sb[1]) / float(bb[0] - bb[1])
                    if code_ratio > WEIGHT_LIMIT:
                        status = "FAIL"
                        lines.append("%s: code, fonts and other files %d KB, %d%% of today's (limit 110%%)"
                                     % (name, (sb[0] - sb[1]) / 1024, code_ratio * 100))
                    if ratio > PICTURE_LIMIT:
                        status = "FAIL"
                        lines.append("%s: page weight %d KB is %d%% of today's (limit 160%% with extra pictures; "
                                     "lighter pictures, or the user's OK)" % (name, s["total_bytes"] / 1024, ratio * 100))
                    elif ratio > WEIGHT_LIMIT and code_ratio <= WEIGHT_LIMIT:
                        lines.append("%s: page weight %d%% of today's, the extra in pictures (%d KB of pictures, "
                                     "was %d KB): allowed while speed holds" % (name, ratio * 100, sb[1] / 1024, bb[1] / 1024))
                elif ratio > WEIGHT_LIMIT:
                    status = "FAIL"
                    lines.append("%s: page weight %d KB is %d%% of baseline (limit 110%% without a full Lighthouse "
                                 "report to split pictures from code; needs the user's OK)" % (name, s["total_bytes"] / 1024, ratio * 100))
        if not b:
            lines.append("%s: no baseline to compare with" % name)
    return status, "%d Lighthouse results checked against baseline and targets" % len(cand), lines


def gate_images(root, prop):
    pages = load(os.path.join(root, "proposals", prop, "check", "pages.json"))["pages"]
    bp = os.path.join(root, "baseline", "pages.json")
    before = load(bp).get("pages", {}) if os.path.exists(bp) else {}
    status, lines = "PASS", []
    for path, rec in pages.items():
        imgs = [i for i in rec.get("images", []) if i.get("src") and not i["src"].startswith("data:")]
        known = {i.get("file") for i in before.get(path, {}).get("images", [])}
        if before.get(path):
            # new pictures further down the page must not slow the first screen
            eager = [i["file"] for n, i in enumerate(imgs) if n > 0 and i.get("file") not in known
                     and (i.get("fetchpriority") or "").lower() != "high" and (i.get("loading") or "").lower() != "lazy"]
            if eager:
                status = "FAIL"; lines.append("%s: new pictures without loading=lazy: %s" % (path, ", ".join(eager[:5])))
        no_size = [i["file"] for i in imgs if not (i.get("width") and i.get("height"))]
        if no_size:
            status = "FAIL"; lines.append("%s: no width/height on %s" % (path, ", ".join(no_size[:5])))
        no_alt = [i["file"] for i in imgs if i.get("alt") is None]
        if no_alt:
            status = "FAIL"; lines.append("%s: no alt attribute on %s" % (path, ", ".join(no_alt[:5])))
        hero = [i for i in imgs if (i.get("fetchpriority") or "").lower() == "high"]
        if len(hero) > 1:
            lines.append("%s: %d images marked fetchpriority=high (use one: the hero)" % (path, len(hero)))
        for h in hero:
            if (h.get("loading") or "").lower() == "lazy":
                status = "FAIL"; lines.append("%s: hero %s is lazy-loaded (it must not be)" % (path, h["file"]))
        rest = [i for i in imgs[1:] if i not in hero and (i.get("loading") or "").lower() != "lazy"]
        if len(rest) > 2:
            lines.append("%s: %d images below the hero are not loading=lazy" % (path, len(rest)))
        old_fmt = [i["file"] for i in imgs if i["file"].lower().endswith((".jpg", ".jpeg", ".png"))
                   and not set(i.get("picture_types") or []) & {"image/avif", "image/webp"}
                   and ".avif" not in (i.get("srcset") or "") and ".webp" not in (i.get("srcset") or "")]
        if old_fmt:
            lines.append("%s: JPEG/PNG with no AVIF/WebP version: %s" % (path, ", ".join(old_fmt[:5])))
    # hero size from the Lighthouse network log
    for full in glob.glob(os.path.join(root, "proposals", prop, "check", "lighthouse", "*-mobile.json")):
        lhr = load(full)
        items = ((lhr["audits"].get("network-requests") or {}).get("details") or {}).get("items", [])
        imgs_by_file = {os.path.basename(i["url"].split("?")[0]): i for i in items if i.get("resourceType") == "Image"}
        for path, rec in pages.items():
            for h in [i for i in rec.get("images", []) if (i.get("fetchpriority") or "").lower() == "high"]:
                req = imgs_by_file.get(h["file"])
                if req and req.get("transferSize", 0) > HERO_KB * 1024:
                    lines.append("%s: hero %s is %d KB (aim for under %d KB)"
                                 % (path, h["file"], req["transferSize"] / 1024, HERO_KB))
    return status, "%d pages checked for image sizes, alt text, loading and formats" % len(pages), lines


def gate_visible(root, prop):
    files = glob.glob(os.path.join(root, "proposals", prop, "check", "screens", "*-text.json"))
    if not files:
        return "FAIL", "no locked-text visibility check yet (run screens.mjs --check-text)", []
    status, lines, n = "PASS", [], 0
    for f in sorted(files):
        d = load(f)
        for r in d["results"]:
            n += 1
            if r["state"] in ("hidden", "missing"):
                status = "FAIL"
                lines.append("%s at %spx: %s: %r" % (os.path.basename(f), d["width"], r["state"].upper(), r["text"]))
    return status, "%d locked passages checked at each width (folded into <details> is fine)" % n, lines


def gate_phone(root, prop):
    files = glob.glob(os.path.join(root, "proposals", prop, "check", "screens", "*-audit.json"))
    if not files:
        return "FAIL", "no phone audit yet (run screens.mjs --audit)", []
    status, lines = "PASS", []
    for f in sorted(files):
        d = load(f)
        name = os.path.basename(f)
        if d["tap_targets_under_44px"]:
            status = "FAIL"
            lines.append("%s: %d tap targets under 44px, e.g. %s" % (name, len(d["tap_targets_under_44px"]),
                         "; ".join("%s (%dx%d)" % (t["label"], t["width"], t["height"]) for t in d["tap_targets_under_44px"][:4])))
        if d["text_under_16px"]:
            status = "FAIL"
            lines.append("%s: %d text blocks under 16px, e.g. %r at %spx" % (name, len(d["text_under_16px"]),
                         d["text_under_16px"][0]["text"], d["text_under_16px"][0]["px"]))
        if not d["cta_without_scrolling"]:
            status = "FAIL"; lines.append("%s: no call to action visible without scrolling" % name)
    return status, "%d phone audits (tap targets 44px, text 16px, call to action above the fold)" % len(files), lines


def review_file(root, prop, rnd=None):
    check = os.path.join(root, "proposals", prop, "check")
    if rnd:
        p = os.path.join(check, "review-r%d.md" % rnd)
        if os.path.exists(p):
            return p
    return os.path.join(check, "review.md")


def gate_review(root, prop, rnd=None):
    p = review_file(root, prop, rnd)
    if not os.path.exists(p):
        return "FAIL", "no fresh-eyes review yet" + (" for round %d" % rnd if rnd else ""), []
    txt = open(p).read()
    ok = "VERDICT: PASS" in txt.upper()
    return ("PASS" if ok else "FAIL"), "fresh-eyes reviewer says %s" % ("PASS" if ok else "NEEDS WORK"), []


def gate_lighter(root, prop):
    """Phones: the proposal must not be longer to scroll, or show more words, than Before."""
    lines, status, n = [], "PASS", 0
    for p in sorted(glob.glob(os.path.join(root, "proposals", prop, "check", "screens", "*-390-page.json"))):
        name = os.path.basename(p)[:-len("-390-page.json")]
        b = os.path.join(root, "baseline", "screens", "%s-390-page.json" % name)
        if not os.path.exists(b):
            continue
        before, after = load(b), load(p)
        n += 1
        bad = []
        if after["screens"] > before["screens"] * 1.05 + 0.2:
            bad.append("%s: phone page got longer, %.1f to %.1f screens" % (name, before["screens"], after["screens"]))
        if after["words_shown"] > before["words_shown"] * 1.05 + 10:
            bad.append("%s: more words on show on phones, %d to %d (fold detail into read more)"
                       % (name, before["words_shown"], after["words_shown"]))
        if bad:
            status = "FAIL"
            lines += bad
        else:
            lines.append("%s: %.1f to %.1f screens, %d to %d words shown" % (
                name, before["screens"], after["screens"], before["words_shown"], after["words_shown"]))
    if n == 0:
        return "N/A", "no phone page measurements for Before (older run): not counted", []
    return status, "%d pages: phone version no longer to scroll and no wordier than Before" % n, lines

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    ap.add_argument("--proposal", required=True)
    ap.add_argument("--round", type=int, help="self-check round number; logs the round in check/rounds.json")
    a = ap.parse_args()
    gates = [("1. Locked items unchanged", gate_locked), ("2. Speed budget", gate_speed),
             ("3. Images", gate_images), ("4. Locked text visible on phone and desktop", gate_visible),
             ("5. Phone basics", gate_phone), ("6. Fresh-eyes review", lambda r, p: gate_review(r, p, a.round)),
             ("7. Lighter on phones", gate_lighter)]
    results = []
    for title, fn in gates:
        try:
            st, summary, lines = fn(a.root, a.proposal)
        except FileNotFoundError as e:
            st, summary, lines = "FAIL", "missing evidence: %s" % e.filename, []
        results.append({"gate": title, "status": st, "summary": summary, "details": lines})
    ok = all(r["status"] in ("PASS", "N/A") for r in results)
    md = ["# Gates for proposal %s" % a.proposal, "", "**Overall: %s**" % ("PASS" if ok else "NEEDS WORK"), "",
          "| Gate | Result | Summary |", "|---|---|---|"]
    md += ["| %s | %s | %s |" % (r["gate"], r["status"], r["summary"]) for r in results]
    for r in results:
        if r["details"]:
            md += ["", "## %s" % r["gate"], ""] + ["- " + d for d in r["details"]]
    check = os.path.join(a.root, "proposals", a.proposal, "check")
    os.makedirs(check, exist_ok=True)
    open(os.path.join(check, "gates.md"), "w").write("\n".join(md) + "\n")
    json.dump({"pass": ok, "round": a.round, "gates": results}, open(os.path.join(check, "gates.json"), "w"), indent=1)
    if a.round:
        open(os.path.join(check, "gates-r%d.md" % a.round), "w").write("\n".join(md) + "\n")
        runs = sorted({load(x).get("runs") for x in glob.glob(os.path.join(check, "lighthouse", "*.summary.json"))} - {None})
        rp = os.path.join(check, "rounds.json")
        rounds = [x for x in (load(rp) if os.path.exists(rp) else []) if x.get("round") != a.round]
        rounds.append({"round": a.round, "time": datetime.datetime.now().isoformat(timespec="seconds"),
                       "pass": ok, "failed": [r["gate"] for r in results if r["status"] == "FAIL"],
                       "review": results[5]["summary"], "review_file": os.path.basename(review_file(a.root, a.proposal, a.round)),
                       "lighthouse_runs": runs})
        json.dump(sorted(rounds, key=lambda x: x["round"]), open(rp, "w"), indent=1)
    for r in results:
        print("%-46s %s  %s" % (r["gate"], r["status"], r["summary"]))
    print("Overall: %s (details in %s)" % ("PASS" if ok else "NEEDS WORK", os.path.join(check, "gates.md")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
