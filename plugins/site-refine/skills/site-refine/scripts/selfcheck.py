#!/usr/bin/env python3
"""selfcheck.py - run every measurement for every page in scope, in one command.

Three uses:
  Stage 1, the live site (screenshots, phone audit, page facts, Lighthouse) into baseline/:
    python3 selfcheck.py --root site-refine --live
  Any other address measured the same way (a local copy, or any other proposal):
    python3 selfcheck.py --root site-refine --live --base http://localhost:4174 [--into proposal]
  Stage 5, the unchanged site served locally (Lighthouse only) into baseline/lighthouse-local/:
    python3 selfcheck.py --root site-refine --local-baseline --base http://localhost:4173
  Stage 6, one self-check round on a proposal (snapshot, locked text, screenshots, Lighthouse):
    python3 selfcheck.py --root site-refine --proposal a-polish --base http://localhost:4174 [--lighthouse-runs 1]

Pages come from <root>/scope.json ("pages": {"home": "/", ...}), or pages-in-scope.txt
(one "name /path" per line) for older runs. It carries on past a failing page, records the
error, and exits 1 if anything failed. Writes selfcheck.json next to its results.
Allow about 1-2 minutes a page with Lighthouse (3 runs), so run it in the background and
wait for it with waitfor.py (see SKILL.md), not page by page.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def now():
    return datetime.datetime.now().strftime("%H:%M:%S")


def load_scope(root):
    p = os.path.join(root, "scope.json")
    if os.path.exists(p):
        sc = json.load(open(p))
        return sc.get("domain"), list(sc.get("pages", {}).items())
    pages = []
    t = os.path.join(root, "pages-in-scope.txt")
    if os.path.exists(t):
        for line in open(t):
            parts = line.split()
            if len(parts) >= 2 and not line.startswith("#"):
                pages.append((parts[0], parts[1]))
    domain = None
    pj = os.path.join(root, "baseline", "protect.json")
    if os.path.exists(pj):
        domain = json.load(open(pj)).get("site_host")
    return domain, pages


def run(cmd, log, timeout):
    """Run one step; return an error string or None. Output is appended to the log file."""
    with open(log, "a") as f:
        f.write("\n$ %s\n" % " ".join(cmd))
        f.flush()
        try:
            r = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "timed out after %ds: %s" % (timeout, os.path.basename(cmd[1]))
    return None if r.returncode == 0 else "exit %d: %s" % (r.returncode, os.path.basename(cmd[1]))


def tail(log, n=2):
    try:
        lines = [x.rstrip() for x in open(log) if x.strip() and not x.startswith("$ ")]
        return lines[-n:]
    except OSError:
        return []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="the site-refine working folder")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="measure the live site into baseline/")
    mode.add_argument("--local-baseline", action="store_true", help="Lighthouse on the unchanged local copy")
    mode.add_argument("--proposal", help="proposal folder name, e.g. a-polish")
    ap.add_argument("--base", help="local preview address, e.g. http://localhost:4174")
    ap.add_argument("--lighthouse-runs", type=int, default=3, help="3 for the final round (default), 1 to save time earlier")
    ap.add_argument("--skip-lighthouse", action="store_true")
    ap.add_argument("--only", help="comma-separated page names to check (default: all in scope)")
    ap.add_argument("--into", help="with --live: write to <root>/<into>/ instead of <root>/baseline/")
    a = ap.parse_args()
    R = a.root
    domain, pages = load_scope(R)
    if not pages:
        sys.exit("No pages in scope: write %s/scope.json first (Stage 0)." % R)
    if a.only:
        keep = set(a.only.split(","))
        pages = [p for p in pages if p[0] in keep]
    if a.live:
        if not domain and not a.base:
            sys.exit("No domain in scope.json (or give --base).")
        base = a.base.rstrip("/") if a.base else "https://" + domain
        out = os.path.join(R, a.into or "baseline")
        lh_dir = os.path.join(out, "lighthouse-live" if not a.into else "lighthouse")
        label = "%s (%s)" % (a.into or "live site", base)
    elif a.local_baseline:
        if not a.base:
            sys.exit("--local-baseline needs --base (the local preview of the unchanged site).")
        base, out = a.base.rstrip("/"), os.path.join(R, "baseline")
        lh_dir, label = os.path.join(out, "lighthouse-local"), "unchanged site, served locally"
    else:
        if not a.base:
            sys.exit("--proposal needs --base (the proposal's local preview).")
        base, out = a.base.rstrip("/"), os.path.join(R, "proposals", a.proposal, "check")
        lh_dir, label = os.path.join(out, "lighthouse"), "proposal " + a.proposal
    os.makedirs(out, exist_ok=True)
    log = os.path.join(out, "selfcheck.log")
    started = datetime.datetime.now().isoformat(timespec="seconds")
    open(log, "a").write("\n===== selfcheck %s (%s) %s =====\n" % (label, base, started))
    print("Checking %s: %d pages, Lighthouse %s. Log: %s" % (
        label, len(pages), "off" if a.skip_lighthouse else "%d run(s)" % a.lighthouse_runs, log), flush=True)
    errors = []
    py = [sys.executable, "-I"]

    if a.proposal:
        print("%s snapshot of the proposal" % now(), flush=True)
        err = run(py + [os.path.join(HERE, "snapshot.py"), base, "--out", os.path.join(out, "pages.json"),
                        "--paths-from", os.path.join(R, "baseline", "pages.json"), "--site-host", domain or ""],
                  log, 1800)
        if err:
            errors.append("snapshot: " + err)

    for name, path in pages:
        print("%s %s %s" % (now(), name, path), flush=True)
        url = base + path
        if not a.local_baseline:
            cmd = ["node", os.path.join(HERE, "screens.mjs"), "--url", url, "--out", os.path.join(out, "screens"),
                   "--name", name, "--audit"]
            if a.proposal:
                locked = os.path.join(out, "locked-%s.json" % name)
                r = subprocess.run(py + [os.path.join(HERE, "protect.py"), "locked-text", "--protect",
                                         os.path.join(R, "baseline", "protect.json"), "--page", path],
                                   capture_output=True, text=True)
                if r.returncode == 0:
                    open(locked, "w").write(r.stdout)
                    cmd += ["--check-text", locked]
                else:
                    errors.append("%s locked text: %s" % (name, (r.stderr or "failed").strip()[:200]))
            err = run(cmd, log, 600)
            if err:
                errors.append("%s screenshots: %s" % (name, err))
        if not a.skip_lighthouse:
            err = run(py + [os.path.join(HERE, "lighthouse.py"), url, "--out", lh_dir, "--name", name,
                            "--runs", str(a.lighthouse_runs)], log, 1500)
            if err:
                errors.append("%s Lighthouse: %s" % (name, err))
        for line in tail(log):
            print("    " + line[:150], flush=True)

    summary = {"mode": "live" if a.live else "local-baseline" if a.local_baseline else "proposal",
               "proposal": a.proposal, "base": base, "started": started,
               "finished": datetime.datetime.now().isoformat(timespec="seconds"),
               "lighthouse_runs": None if a.skip_lighthouse else a.lighthouse_runs,
               "pages": [{"name": n, "path": p} for n, p in pages], "errors": errors}
    json.dump(summary, open(os.path.join(out, "selfcheck.json" if not a.local_baseline else "selfcheck-local.json"), "w"),
              indent=1)
    print("%s finished: %d pages, %d problems%s" % (now(), len(pages), len(errors),
                                                   "".join("\n  - " + e for e in errors)), flush=True)
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
