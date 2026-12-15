#!/usr/bin/env python3
"""lighthouse.py - Lighthouse scores for one page, mobile and desktop, median of 3 runs.

Uses the Lighthouse command line tool if it is installed. If it is not and the page
is public, it falls back to Google's PageSpeed Insights API (same Lighthouse engine,
run by Google; an optional key can be set in the PSI_API_KEY environment variable and
is never printed). Local previews (localhost) need the command line tool: if it is
missing this exits with code 3 so the skill can ask the user to approve installing it
(npm install -g lighthouse).

  python3 lighthouse.py https://example.co.uk/ --out site-refine/baseline/lighthouse-live --name home
  python3 lighthouse.py http://localhost:4174/ --out site-refine/proposals/a-polish/check/lighthouse --name home

Writes <name>-mobile.json and <name>-desktop.json (the full Lighthouse report of the
median run) and <name>-mobile.summary.json / <name>-desktop.summary.json (the scores).
"""
import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

CATS = ["performance", "accessibility", "best-practices", "seo"]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def is_local(url):
    h = urllib.parse.urlparse(url).hostname or ""
    return h in ("localhost", "127.0.0.1", "::1") or h.endswith((".localhost", ".test"))


def run_cli(url, form):
    lh = shutil.which("lighthouse")
    out = tempfile.NamedTemporaryFile(suffix=".json", delete=False).name
    cmd = [lh, url, "--output=json", "--output-path=" + out, "--quiet",
           "--only-categories=" + ",".join(CATS),
           "--chrome-flags=--headless=new --no-first-run --no-default-browser-check"]
    if form == "desktop":
        cmd.append("--preset=desktop")
    env = dict(os.environ)
    if os.path.exists(CHROME) and "CHROME_PATH" not in env:
        env["CHROME_PATH"] = CHROME
    subprocess.run(cmd, check=True, env=env, timeout=240,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(out) as f:
        lhr = json.load(f)
    os.unlink(out)  # our own temp file
    return lhr, None


def run_psi(url, form):
    q = [("url", url), ("strategy", form)] + [("category", c.upper().replace("-", "_")) for c in CATS]
    key = os.environ.get("PSI_API_KEY")
    if key:
        q.append(("key", key))
    api = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed?" + urllib.parse.urlencode(q)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(api, timeout=180) as r:
                data = json.load(r)
            return data["lighthouseResult"], data.get("loadingExperience")
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(20 * (attempt + 1))
                continue
            raise RuntimeError("PageSpeed Insights said %s (it may be rate-limited; set PSI_API_KEY or install Lighthouse)" % e.code)


def summarise(lhr, field, source, url, form, runs):
    a = lhr["audits"]
    num = lambda k: (a.get(k) or {}).get("numericValue")
    s = {
        "url": url, "form": form, "source": source, "runs": runs,
        "fetched": lhr.get("fetchTime"),
        "scores": {c: round((lhr["categories"].get(c, {}).get("score") or 0) * 100) for c in CATS},
        "lcp_ms": num("largest-contentful-paint"),
        "cls": num("cumulative-layout-shift"),
        "tbt_ms": num("total-blocking-time"),
        "fcp_ms": num("first-contentful-paint"),
        "total_bytes": num("total-byte-weight"),
        "failing_audits": sorted(k for k, v in a.items()
                                 if v.get("score") is not None and v.get("score") < 0.9
                                 and v.get("scoreDisplayMode") in ("binary", "numeric", "metricSavings")),
    }
    if field and field.get("metrics"):
        m = field["metrics"]
        s["field_data"] = {k: v.get("percentile") for k, v in m.items()}
        s["inp_ms_field"] = (m.get("INTERACTION_TO_NEXT_PAINT") or {}).get("percentile")
    s["note"] = ("INP needs real visitors (field data). Lab runs use Total Blocking Time (tbt_ms) "
                 "as the stand-in: under 200 ms is good.")
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--forms", default="mobile,desktop")
    a = ap.parse_args()

    have_cli = shutil.which("lighthouse") is not None
    if not have_cli and is_local(a.url):
        print("Lighthouse is not installed, and Google's PageSpeed service cannot reach a local preview.\n"
              "Ask the user to approve: npm install -g lighthouse (downloads the Lighthouse package from npm).")
        sys.exit(3)
    source = "lighthouse command line" if have_cli else "PageSpeed Insights API"
    os.makedirs(a.out, exist_ok=True)
    for form in a.forms.split(","):
        results = []
        for i in range(a.runs):
            try:
                lhr, field = (run_cli if have_cli else run_psi)(a.url, form)
            except (RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
                print("Lighthouse could not run on %s (%s).\n%s" % (a.url, e,
                      "Google's free PageSpeed API often refuses requests without a key. Best fix: ask the user "
                      "to approve installing Lighthouse (npm install -g lighthouse)." if not have_cli else
                      "Check the page loads in Chrome, then try again."))
                sys.exit(4)
            perf = (lhr["categories"]["performance"].get("score") or 0) * 100
            results.append((perf, lhr, field))
            sys.stderr.write("  %s run %d: performance %d\n" % (form, i + 1, perf))
            if not have_cli:
                time.sleep(3)  # go easy on Google's free API
        results.sort(key=lambda r: r[0])
        perf, lhr, field = results[len(results) // 2]
        with open(os.path.join(a.out, "%s-%s.json" % (a.name, form)), "w") as f:
            json.dump(lhr, f)
        s = summarise(lhr, field, source, a.url, form, a.runs)
        s["performance_all_runs"] = [round(r[0]) for r in results]
        with open(os.path.join(a.out, "%s-%s.summary.json" % (a.name, form)), "w") as f:
            json.dump(s, f, indent=1)
        sc = s["scores"]
        print("%s %s: performance %d, accessibility %d, best practices %d, SEO %d | LCP %.1fs, CLS %.3f, TBT %d ms, %d KB"
              % (a.name, form, sc["performance"], sc["accessibility"], sc["best-practices"], sc["seo"],
                 (s["lcp_ms"] or 0) / 1000, s["cls"] or 0, s["tbt_ms"] or 0, (s["total_bytes"] or 0) / 1024))


if __name__ == "__main__":
    main()
