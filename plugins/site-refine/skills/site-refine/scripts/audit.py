#!/usr/bin/env python3
"""audit.py - the final check that a site-refine run is complete before the user sees it.

Checks that every stage left its evidence, every page in scope was measured, findings and
changes are split by desktop and phone and linked to each other, the design direction was
written, every change people can see has Today and After pictures, each proposal went through
at least two self-check rounds with a full Lighthouse run at the end, the backup verified,
and AI images stayed inside the budget. A missing file is a FAIL, not a pass.

  python3 audit.py --root site-refine

Writes <root>/check/audit.md and audit.json. Exits 1 if anything FAILs.
"""
import argparse
import datetime
import glob
import json
import os
import sys

DEVICES = ("desktop", "mobile", "both")


def load(p):
    with open(p) as f:
        return json.load(f)


class Audit:
    def __init__(self):
        self.items = []

    def add(self, level, area, text):
        self.items.append({"level": level, "area": area, "text": text})

    def need(self, cond, area, ok_text, fail_text, level="FAIL"):
        self.add("PASS" if cond else level, area, ok_text if cond else fail_text)
        return cond


def proposals(R, scope=None):
    """Proposal folders: listed in scope.json, or any with changes.json or CHANGES.md (not the unchanged copy)."""
    if scope and scope.get("proposals"):
        return list(scope["proposals"])
    return sorted(os.path.basename(d) for d in glob.glob(os.path.join(R, "proposals", "*"))
                  if os.path.isdir(d) and os.path.basename(d) not in ("base", "baseline", "current")
                  and (os.path.exists(os.path.join(d, "changes.json")) or os.path.exists(os.path.join(d, "CHANGES.md"))))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True)
    a = ap.parse_args()
    R = a.root
    A = Audit()
    B = os.path.join(R, "baseline")

    # Stage 0: scope
    scope = {}
    if A.need(os.path.exists(os.path.join(R, "scope.json")), "Intake", "scope.json written",
              "scope.json is missing (domain, brand, pages, image budget)"):
        scope = load(os.path.join(R, "scope.json"))
        A.need(bool(scope.get("domain")) and bool(scope.get("pages")), "Intake",
               "%s, %d pages in scope" % (scope.get("domain"), len(scope.get("pages", {}))),
               "scope.json has no domain or no pages")
    pages = list(scope.get("pages", {}).items())

    # Stage 1: snapshot and live measurements for every page
    pj = os.path.join(B, "pages.json")
    if A.need(os.path.exists(pj), "Snapshot", "pages.json written", "baseline/pages.json is missing"):
        crawled = load(pj).get("pages", {})
        missing = [p for _, p in pages if p not in crawled]
        bad = [p for _, p in pages if p in crawled and crawled[p].get("status") != 200]
        A.need(not missing and not bad, "Snapshot", "every page in scope crawled and returned 200",
               "pages not crawled: %s; not 200: %s" % (missing or "none", bad or "none"))
    for kind, pattern in (("Lighthouse (live)", "lighthouse-live/%s-mobile.summary.json"),
                          ("Lighthouse (live)", "lighthouse-live/%s-desktop.summary.json"),
                          ("Screenshots", "screens/%s-390-fold.png"), ("Screenshots", "screens/%s-1440-fold.png"),
                          ("Phone audit", "screens/%s-390-audit.json"), ("Page facts", "screens/%s-390-page.json")):
        gone = [n for n, _ in pages if not os.path.exists(os.path.join(B, pattern % n))]
        A.need(not gone, "Before", "%s: %s for all %d pages" % (kind, pattern.split("/")[-1].replace("%s", "*"), len(pages)),
               "%s missing for: %s" % (kind, ", ".join(gone)))

    # Stage 2: AI citations
    cp = os.path.join(B, "ai-citations.json")
    if A.need(os.path.exists(cp), "AI citations", "ai-citations.json written", "baseline/ai-citations.json is missing"):
        res = load(cp).get("results", [])
        open_ = [r for r in res if r.get("checked") is None or (r.get("checked") is False and not r.get("note"))]
        done = sum(1 for r in res if r.get("checked"))
        A.need(not open_, "AI citations", "%d of %d checks done; the rest have a recorded reason" % (done, len(res)),
               "%d checks have no result and no reason" % len(open_))
    A.need(os.path.exists(os.path.join(B, "citability.json")), "AI citations", "predictions written",
           "baseline/citability.json is missing")

    # Stage 3: lock, report, backup
    A.need(os.path.exists(os.path.join(B, "protect.json")), "Lock", "protect.json written", "baseline/protect.json is missing")
    A.need(os.path.exists(os.path.join(B, "report.md")), "Report", "baseline/report.md written", "baseline/report.md is missing")
    ok_marks = glob.glob(os.path.join(R, "backup", "*", "BACKUP-OK.txt"))
    manifests = glob.glob(os.path.join(R, "backup", "*", "MANIFEST.sha256"))
    if ok_marks:
        A.add("PASS", "Backup", open(sorted(ok_marks)[-1]).read().strip())
    elif manifests:
        A.add("WARN", "Backup", "backup has a checksum list but no BACKUP-OK.txt (older run): check backup.sh said Backup OK")
    else:
        A.add("FAIL", "Backup", "no verified backup in backup/")

    # Stage 4: findings split by device
    fp = os.path.join(R, "review", "findings.json")
    findings = {}
    if A.need(os.path.exists(fp), "Findings", "review/findings.json written", "review/findings.json is missing"):
        fl = load(fp)
        findings = {f.get("id"): f for f in fl}
        bad = [f.get("id", "?") for f in fl if f.get("device") not in DEVICES or not f.get("found") or not f.get("why")]
        A.need(not bad, "Findings", "%d findings, each with device, what was found and why it matters" % len(fl),
               "findings missing device/found/why: %s" % ", ".join(map(str, bad)))
        for dev, word in (("desktop", "desktop"), ("mobile", "phone and iPad")):
            n = sum(1 for f in fl if f.get("device") == dev and f.get("impact") != "keep")
            A.need(n > 0, "Findings", "%d %s-only findings" % (n, word), "no %s-only findings: review %s on its own" % (word, word))

    # Stage 4: the design direction, decided before anything is built
    dp = os.path.join(R, "review", "design.json")
    if A.need(os.path.exists(dp), "Design", "review/design.json written",
              "review/design.json is missing: write the design direction (see SKILL.md) before building"):
        d = load(dp)
        miss = [k for k in ("today", "direction", "desktop", "mobile") if not d.get(k)]
        A.need(not miss, "Design", "design direction covers today, the direction, desktop and phones",
               "design.json has nothing for: %s" % ", ".join(miss))
        A.need(isinstance(d.get("pictures"), list), "Design", "picture plan lists %d pictures" % len(d.get("pictures") or []),
               "design.json has no pictures list (use [] if no picture is added or changed)")

    # the ideas round (see SKILL.md)
    ip = os.path.join(R, "review", "ideas.json")
    ideas = []
    if A.need(os.path.exists(ip), "Ideas", "review/ideas.json written (the ideas round)",
              "review/ideas.json is missing: run the ideas round (see SKILL.md) before building"):
        ideas = load(ip) or []
        desks = {str(x.get("desk", "")).split(" ")[0] for x in ideas}
        A.need(len(ideas) >= 25, "Ideas", "%d ideas from %d experts" % (len(ideas), len(desks)),
               "only %d ideas (at least 25, from the seven experts in the ideas round)" % len(ideas),
               level="FAIL" if len(ideas) < 15 else "WARN")
        unexplained = [x.get("id", "?") for x in ideas if "picked" not in x or not x.get("why")]
        A.need(not unexplained, "Ideas", "every idea is marked picked or not, with a reason",
               "ideas with no picked/why: %s" % ", ".join(map(str, unexplained[:12])))
        picked = [x for x in ideas if x.get("picked")]
        A.need(8 <= len(picked) <= 20, "Ideas", "%d ideas picked" % len(picked),
               "%d ideas picked (aim for 10-15)" % len(picked), level="WARN")
    if os.path.exists(dp):
        A.need(bool((load(dp) or {}).get("signature")), "Design", "a signature element is chosen",
               "design.json has no signature element (see the ideas round in SKILL.md)")

    # Stage 5 and 6: each proposal
    props = proposals(R, scope)
    follow_on = bool(props) and all((load(os.path.join(R, "proposals", P, "changes.json")) or {}).get("built_on")
                                    for P in props if os.path.exists(os.path.join(R, "proposals", P, "changes.json")))
    A.need(len(props) >= (1 if follow_on else 2), "Proposals", "%d proposal%s: %s%s" % (
               len(props), "" if len(props) == 1 else "s", ", ".join(props), " (a follow-on run)" if follow_on else ""),
           "expected two proposals (A and B), found %d" % len(props))
    built_ideas = set()

    def idea_ids(x):
        # "idea" is one id ("I3"), a list (["CO6", "CO8"]) or a comma string ("CO6, CO8").
        v = x.get("idea")
        if not v:
            return []
        return [str(i).strip() for i in (v if isinstance(v, list) else str(v).split(",")) if str(i).strip()]
    budget = scope.get("image_budget") or 0
    for P in props:
        D = os.path.join(R, "proposals", P)
        cj = os.path.join(D, "changes.json")
        if A.need(os.path.exists(cj), P, "changes.json written", "changes.json is missing"):
            c = load(cj)
            ch = c.get("changes", [])
            for x in ch + c.get("not_done", []):
                built_ideas.update(idea_ids(x))
            bad = [x.get("id", "?") for x in ch if x.get("device") not in DEVICES or not x.get("what") or not x.get("why")]
            A.need(not bad, P, "%d changes, each with device, what and why" % len(ch),
                   "changes missing device/what/why: %s" % ", ".join(map(str, bad)))
            for dev, word in (("desktop", "desktop"), ("mobile", "phone and iPad")):
                n = sum(1 for x in ch if x.get("device") == dev)
                A.need(n > 0, P, "%d %s changes" % (n, word), "no %s-only changes" % word)
            if findings:
                unknown = sorted({f for x in ch for f in x.get("fixes", []) if f not in findings})
                unlinked = [x.get("id", "?") for x in ch if not x.get("fixes")]
                A.need(not unknown and not unlinked, P, "every change names the finding it fixes",
                       "changes with no finding: %s; unknown finding ids: %s" % (unlinked or "none", unknown or "none"))
                fixed = {f for x in ch for f in x.get("fixes", [])} | {n.get("finding") for n in c.get("not_done", [])}
                open_high = [k for k, f in findings.items() if f.get("impact") == "high" and k not in fixed]
                A.need(not open_high, P, "every high-impact finding fixed or explained",
                       "high-impact findings neither fixed nor in not_done: %s" % ", ".join(open_high))
            # every change people can see is pictured, Today and After (sections.py)
            sp = os.path.join(D, "check", "sections.json")
            if A.need(os.path.exists(sp), P, "sections.json written (Today and After pictures of each change)",
                      "no sections.json: run sections.py for this proposal"):
                sec = load(sp).get("changes", {})
                need_w = {"desktop": ["1440"], "mobile": ["390"], "both": ["1440", "390"]}
                shown = [x for x in ch if x.get("visible") is not False and not x.get("same_as")]
                missing, no_today = [], []
                for x in shown:
                    rec = sec.get(x.get("id")) or {}
                    for w in [str(v) for v in x.get("widths") or []] or need_w.get(x.get("device"), ["1440", "390"]):
                        slot = (rec.get("widths") or {}).get(w) or {}
                        if not slot.get("after"):
                            missing.append("%s at %s" % (x.get("id"), w))
                        elif not slot.get("before") and slot.get("before_note") != "new: not on the page today":
                            no_today.append("%s at %s" % (x.get("id"), w))
                A.need(not missing, P, "%d change%s people can see, each with an After picture" % (len(shown), "" if len(shown) == 1 else "s"),
                       "no After picture for: %s (give the change a \"section\" selector and run sections.py, "
                       "or mark it \"visible\": false if nobody can see it)" % ", ".join(missing))
                A.need(not no_today, P, "every After picture has a Today picture beside it",
                       "no Today picture for: %s (set before_section, or null if the part is new)" % ", ".join(no_today))
                hidden = [x for x in ch if x.get("visible") is False]
                if ch and len(hidden) * 2 > len(ch):
                    A.add("WARN", P, "%d of %d changes are marked as nothing to see: check that is true" % (len(hidden), len(ch)))
        rp = os.path.join(D, "check", "rounds.json")
        rounds = load(rp) if os.path.exists(rp) else []
        A.need(len(rounds) >= 2, P, "%d self-check rounds" % len(rounds),
               "%d self-check round(s): at least 2 are needed (gates.py --round N)" % len(rounds))
        if rounds:
            last = rounds[-1]
            if last["pass"]:
                A.add("PASS", P, "last round (%d) passed every gate" % last["round"])
            elif len(rounds) >= 4:
                A.add("WARN", P, "still failing after %d rounds (%s): must be explained in the report"
                      % (len(rounds), ", ".join(last["failed"])))
            else:
                A.add("FAIL", P, "last round (%d) failed %s: fix and run another round" % (last["round"], ", ".join(last["failed"])))
            A.need(last.get("lighthouse_runs") == [3], P, "last round used 3 Lighthouse runs per page",
                   "last round's Lighthouse runs were %s: the final round must use 3" % last.get("lighthouse_runs"))
            gj = os.path.join(D, "check", "gates.json")
            if os.path.exists(gj):
                A.need(load(gj).get("round") == last["round"], P, "gates.json is from the last round",
                       "gates.json is not from the last round: run gates.py --round %d again" % last["round"])
        sc = os.path.join(D, "check", "selfcheck.json")
        if os.path.exists(sc):
            s = load(sc)
            n = len(s.get("pages", []))
            A.need(n >= len(pages) and not s.get("errors"), P, "last selfcheck covered %d pages with no errors" % n,
                   "last selfcheck: %d of %d pages, errors: %s" % (n, len(pages), "; ".join(s.get("errors", []))[:300]))
        else:
            A.add("FAIL", P, "no selfcheck.json: run selfcheck.py on this proposal")

    if ideas:
        unbuilt = [str(x.get("id")) for x in ideas if x.get("picked") and str(x.get("id")) not in built_ideas
                   and (x.get("needs") in (None, "", "nothing new"))]
        A.need(not unbuilt, "Ideas", "every picked idea that needs nothing new was built (changes name their idea)",
               "picked ideas not built or explained in not_done: %s" % ", ".join(unbuilt[:12]), level="WARN")

    # AI images
    lp = os.path.join(R, "images", "ai-log.json")
    log = load(lp) if os.path.exists(lp) else []
    paid = [e for e in log if not str(e.get("status", "")).startswith("prompt only")]
    A.need(len(paid) <= budget, "AI images", "%d paid image edits (budget %d), %d prompts only" % (len(paid), budget, len(log) - len(paid)),
           "%d paid image edits but the budget was %d" % (len(paid), budget))

    # Hand-over summary
    sp = os.path.join(R, "handover", "summary.json")
    if A.need(os.path.exists(sp), "Hand-over", "summary.json written", "handover/summary.json is missing"):
        s = load(sp)
        A.need(bool(s.get("headline")) and s.get("recommend") in props + ["neither"], "Hand-over",
               "headline and recommendation (%s) given" % s.get("recommend"),
               "summary.json needs a headline and recommend set to one of: %s or neither" % ", ".join(props))

    fails = [i for i in A.items if i["level"] == "FAIL"]
    warns = [i for i in A.items if i["level"] == "WARN"]
    ok = not fails
    out = os.path.join(R, "check")
    os.makedirs(out, exist_ok=True)
    md = ["# Final audit", "", "**%s**: %d checks, %d failed, %d warnings (%s)" % (
        "PASS" if ok else "NEEDS WORK", len(A.items), len(fails), len(warns),
        datetime.datetime.now().strftime("%Y-%m-%d %H:%M")), "", "| Result | Area | Detail |", "|---|---|---|"]
    order = {"FAIL": 0, "WARN": 1, "PASS": 2}
    md += ["| %s | %s | %s |" % (i["level"], i["area"], i["text"].replace("|", "/"))
           for i in sorted(A.items, key=lambda i: order[i["level"]])]
    open(os.path.join(out, "audit.md"), "w").write("\n".join(md) + "\n")
    json.dump({"pass": ok, "time": datetime.datetime.now().isoformat(timespec="seconds"), "items": A.items},
              open(os.path.join(out, "audit.json"), "w"), indent=1)
    for i in sorted(A.items, key=lambda i: order[i["level"]]):
        if i["level"] != "PASS":
            print("%-4s %-14s %s" % (i["level"], i["area"], i["text"]))
    print("Audit: %s (%d checks, %d failed, %d warnings). Details: %s" % (
        "PASS" if ok else "NEEDS WORK", len(A.items), len(fails), len(warns), os.path.join(out, "audit.md")))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
