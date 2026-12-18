#!/usr/bin/env python3
"""speed.py - speed, Core Web Vitals and Lighthouse checks for one public page.

Two ways to measure, and it says which one it used:
  1. Lighthouse on this computer, if the `lighthouse` command is installed.
     It opens the page in Chrome with a new, empty profile, the way a first-time
     visitor would, and takes the middle of several runs.
  2. Google's PageSpeed Insights service, only with --allow-pagespeed. Google
     then fetches the page itself, so the page's public address is sent to Google.
     It also returns real-visitor figures (Core Web Vitals from the Chrome UX
     Report) when Google has enough visits to the page or the site.

Real-visitor figures are only ever read from PageSpeed Insights. With
--allow-pagespeed they are fetched even when Lighthouse runs here.

  python3 scripts/speed.py https://shop.example/ --out "<scratch folder>/speed" --name home
  python3 scripts/speed.py https://shop.example/a-product.html --out "<scratch folder>/speed" --name product --forms mobile --allow-pagespeed

Writes only in --out: <name>-<form>.summary.json, the full Lighthouse report as
<name>-<form>.lighthouse.json, and the pictures Lighthouse took with proper phone or
desktop emulation: <name>-<form>-first-screen.jpg (what shows before scrolling),
<name>-<form>-whole-page.webp (the whole page, if Lighthouse made one) and that whole
page cut into screen-high pieces, <name>-<form>-piece-01.png and on. The pieces are cut
by Chrome on this computer from the saved picture alone: nothing is fetched for them.
Each summary also says what made the page slow (slow_parts), so the full Lighthouse
report rarely needs opening. Prints the summaries as JSON. Never changes the page.
Standard library only, plus Lighthouse if it is installed (never installed by this script).
"""
import argparse
import base64
import concurrent.futures
import html
import json
import os
import pathlib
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
WHOLE_PAGE_LIMIT = 16383          # the tallest picture Lighthouse can save (the WebP limit); taller pages are cut short
PSI = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
BROWSERS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "%PROGRAMFILES%\\Google\\Chrome\\Application\\chrome.exe",
    "%PROGRAMFILES(X86)%\\Google\\Chrome\\Application\\chrome.exe",
    "%LOCALAPPDATA%\\Google\\Chrome\\Application\\chrome.exe",
    "%PROGRAMFILES(X86)%\\Microsoft\\Edge\\Application\\msedge.exe",
]
FIELD_NAMES = {
    "LARGEST_CONTENTFUL_PAINT_MS": "lcp_ms",
    "INTERACTION_TO_NEXT_PAINT": "inp_ms",
    "CUMULATIVE_LAYOUT_SHIFT_SCORE": "cls_x100",
    "FIRST_CONTENTFUL_PAINT_MS": "fcp_ms",
    "EXPERIMENTAL_TIME_TO_FIRST_BYTE": "ttfb_ms",
}


def find_browser():
    for path in BROWSERS:
        path = os.path.expanduser(os.path.expandvars(path))
        if "%" not in path and os.path.isfile(path):
            return path
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    return None


def run_lighthouse(url, form, browser):
    lh = shutil.which("lighthouse")
    with tempfile.TemporaryDirectory(prefix="shop-window-lighthouse.") as tmp:
        out = os.path.join(tmp, "report.json")
        cmd = [lh, url, "--output=json", "--output-path=" + out, "--quiet",
               "--only-categories=" + ",".join(CATS),
               "--chrome-flags=--headless=new --no-first-run --no-default-browser-check --disable-extensions"]
        if form == "desktop":
            cmd.append("--preset=desktop")
        env = dict(os.environ)
        if browser and "CHROME_PATH" not in env:
            env["CHROME_PATH"] = browser
        subprocess.run(cmd, check=True, env=env, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       shell=(os.name == "nt"))
        with open(out, encoding="utf-8") as f:
            return json.load(f)


def run_pagespeed(url, form):
    q = [("url", url), ("strategy", form)] + [("category", c.upper().replace("-", "_")) for c in CATS]
    key = os.environ.get("PSI_API_KEY")
    if key:
        q.append(("key", key))
    api = PSI + "?" + urllib.parse.urlencode(q)
    for attempt in range(3):
        try:
            req = urllib.request.Request(api, headers={"User-Agent": "ShopWindow/1.0"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(20 * (attempt + 1))
                continue
            raise RuntimeError("PageSpeed Insights answered %s. Google limits use without a key: wait a few minutes, "
                               "or set PSI_API_KEY in the environment." % e.code)
        except (urllib.error.URLError, OSError) as e:
            raise RuntimeError("PageSpeed Insights could not be reached (%s)." % getattr(e, "reason", e))
    raise RuntimeError("PageSpeed Insights kept refusing. Try again later.")


def field(exp, scope):
    if not exp or not exp.get("metrics"):
        return None
    if exp.get("origin_fallback"):
        scope = "the whole site"
    out = {"scope": scope, "overall": exp.get("overall_category")}
    for k, v in exp["metrics"].items():
        name = FIELD_NAMES.get(k)
        if name and "percentile" in v:
            out[name] = v["percentile"]
            out[name.replace("_ms", "").replace("_x100", "") + "_rating"] = v.get("category")
    if "cls_x100" in out:
        out["cls"] = round(out.pop("cls_x100") / 100.0, 3)
    return out


def own_protocols(audits, page_url):
    """How many of the requests to the page's own host used each HTTP version (h2, h3, http/1.1...), from Lighthouse."""
    host = (urllib.parse.urlsplit(page_url).hostname or "").lower()
    counts = {}
    for item in ((audits.get("network-requests") or {}).get("details") or {}).get("items") or []:
        proto = (item.get("protocol") or "").lower()
        if proto and (urllib.parse.urlsplit(item.get("url") or "").hostname or "").lower() == host:
            counts[proto] = counts.get(proto, 0) + 1
    return counts or None


def items(audits, key):
    return ((audits.get(key) or {}).get("details") or {}).get("items") or []


def nested(audits, key):
    """Every table row and node inside an audit's details, including Lighthouse 13's lists of tables."""
    out = []
    for item in items(audits, key):
        if isinstance(item, dict) and item.get("type") in ("table", "list"):
            out.extend(x for x in (item.get("items") or []) if isinstance(x, dict))
        elif isinstance(item, dict):
            out.append(item)
    return out


def node(n):
    if not isinstance(n, dict) or n.get("type") != "node":
        return None
    return {"selector": (n.get("selector") or "")[:200], "label": (n.get("nodeLabel") or "")[:120],
            "html": (n.get("snippet") or "")[:240]}


def short(url):
    return url if len(url or "") <= 160 else url[:157] + "..."


def kb(n):
    return round((n or 0) / 1024)


def slow_parts(lhr, page_url):
    """What made the page slow, from the Lighthouse report: the main element and how its time was spent, what blocked
    the first view, the biggest files, the pictures that could be smaller, what moved, and outside services' share.
    Reads Lighthouse 13's insights and the older audits that held the same facts."""
    a = lhr.get("audits") or {}
    host = (urllib.parse.urlsplit(lhr.get("finalDisplayedUrl") or lhr.get("finalUrl") or page_url).hostname or "").lower()
    out = {}
    lcp = None
    for key in ("lcp-breakdown-insight", "lcp-discovery-insight", "largest-contentful-paint-element"):
        for row in nested(a, key) + items(a, key):
            lcp = lcp or node(row if row.get("type") == "node" else row.get("node"))
    if lcp:
        out["main_element"] = lcp
    parts = {}
    for row in nested(a, "lcp-breakdown-insight"):
        if row.get("label") and isinstance(row.get("duration"), (int, float)):
            parts[row["label"]] = round(row["duration"])
    for row in nested(a, "largest-contentful-paint-element"):
        if row.get("phase") and isinstance(row.get("timing"), (int, float)):
            parts[row["phase"]] = round(row["timing"])
    if parts:
        out["main_element_time_ms"] = parts
    checks = {}
    for item in items(a, "lcp-discovery-insight"):
        if isinstance(item, dict) and item.get("type") == "checklist":
            checks = {v.get("label"): v.get("value") for v in (item.get("items") or {}).values() if isinstance(v, dict)}
    if "lcp-lazy-loaded" in a and a["lcp-lazy-loaded"].get("score") is not None:
        checks["The main picture is not lazy-loaded"] = a["lcp-lazy-loaded"]["score"] == 1
    if checks:
        out["main_element_checks"] = checks
    blocking = [{"url": short(r.get("url")), "kb": kb(r.get("totalBytes")), "delay_ms": round(r.get("wastedMs") or 0)}
                for r in (items(a, "render-blocking-insight") or items(a, "render-blocking-resources")) if r.get("url")]
    if blocking:
        out["blocking_the_first_view"] = blocking[:6]
    reqs = [r for r in items(a, "network-requests") if r.get("url")]
    reqs.sort(key=lambda r: -(r.get("transferSize") or 0))
    if reqs:
        out["biggest_files"] = [{"url": short(r["url"]), "type": r.get("resourceType"), "kb": kb(r.get("transferSize")),
                                 "from_the_shop": (urllib.parse.urlsplit(r["url"]).hostname or "").lower() == host}
                                for r in reqs[:8]]
    pics = []
    for key in ("image-delivery-insight", "uses-responsive-images", "modern-image-formats", "offscreen-images",
                "uses-optimized-images"):
        for r in items(a, key):
            if not r.get("url") or any(p["url"] == short(r["url"]) for p in pics):
                continue
            why = [x.get("reason") for x in ((r.get("subItems") or {}).get("items") or []) if x.get("reason")]
            pics.append({"url": short(r["url"]), "kb": kb(r.get("totalBytes")), "could_save_kb": kb(r.get("wastedBytes")),
                         "why": why[:3] or [(a.get(key) or {}).get("title")], "element": node(r.get("node"))})
    if pics:
        pics.sort(key=lambda p: -p["could_save_kb"])
        out["pictures_that_could_be_smaller"] = pics[:6]
    moved = [{"element": node(r.get("node")), "score": round(r.get("score") or 0, 4)}
             for r in items(a, "layout-shifts") if node(r.get("node"))]
    if not moved:
        moved = [{"element": node(r.get("node")), "score": round(r.get("score") or 0, 4)}
                 for r in items(a, "layout-shift-elements") if node(r.get("node"))]
    if moved:
        moved.sort(key=lambda m: -m["score"])
        out["what_moved"] = moved[:5]
    third = [{"service": r.get("entity") if isinstance(r.get("entity"), str) else (r.get("entity") or {}).get("text"),
              "kb": kb(r.get("transferSize")), "main_thread_ms": round(r.get("mainThreadTime") or r.get("blockingTime") or 0)}
             for r in (items(a, "third-parties-insight") or items(a, "third-party-summary"))]
    third = [t for t in third if t["service"]]
    if third:
        third.sort(key=lambda t: -t["kb"])
        out["outside_services"] = third[:6]
    js = (a.get("bootup-time") or {}).get("numericValue")
    if js is not None:
        out["javascript_work_ms"] = round(js)
    return out


def summarise(lhr, url, form, source):
    a = lhr["audits"]
    num = lambda k: (a.get(k) or {}).get("numericValue")
    failing = []
    for k, v in a.items():
        mode = v.get("scoreDisplayMode")
        if v.get("score") is not None and v["score"] < 0.9 and mode in ("binary", "numeric", "metricSavings"):
            if k in ("largest-contentful-paint", "cumulative-layout-shift", "total-blocking-time", "first-contentful-paint",
                     "speed-index", "interactive", "max-potential-fid"):
                continue
            cats = [c for c in CATS if any(r.get("id") == k for r in lhr["categories"].get(c, {}).get("auditRefs", []))]
            failing.append({"id": k, "title": v.get("title"), "score": v.get("score"), "shown": v.get("displayValue"),
                            "category": cats[0] if cats else None})
    failing.sort(key=lambda x: (x["score"], x["id"]))
    return {
        "url": url, "form": form, "measured_with": source,
        "lighthouse_version": lhr.get("lighthouseVersion"),
        "fetched": lhr.get("fetchTime"),
        "final_url": lhr.get("finalDisplayedUrl") or lhr.get("finalUrl"),
        "scores": {c: (round(lhr["categories"][c]["score"] * 100) if lhr["categories"].get(c, {}).get("score") is not None else None)
                   for c in CATS},
        "lab": {"lcp_ms": num("largest-contentful-paint"), "cls": num("cumulative-layout-shift"),
                "tbt_ms": num("total-blocking-time"), "fcp_ms": num("first-contentful-paint"),
                "speed_index_ms": num("speed-index"), "server_response_ms": num("server-response-time"),
                "total_kb": round((num("total-byte-weight") or 0) / 1024), "requests":
                    len(((a.get("network-requests") or {}).get("details") or {}).get("items") or []) or None},
        "own_protocols": own_protocols(a, lhr.get("finalDisplayedUrl") or lhr.get("finalUrl") or url),
        "viewport_ok": ((a.get("meta-viewport") or a.get("viewport") or {}).get("score") == 1
                        if (a.get("meta-viewport") or a.get("viewport")) else None),
        "emulation": (lhr.get("configSettings") or {}).get("screenEmulation"),
        "failing_audits": failing[:40],
        "slow_parts": slow_parts(lhr, url),
        "note": "Lab figures come from one simulated visit on this computer or Google's. INP needs real visitors, so the lab "
                "uses Total Blocking Time (tbt_ms) in its place.",
    }


def save_pictures(lhr, out, name, form):
    """Save the pictures Lighthouse took. They use its phone or desktop emulation, so they show the layout a visitor gets."""
    made = {}
    wanted = [("first_screen", ((lhr.get("audits") or {}).get("final-screenshot") or {}).get("details", {}).get("data"), "first-screen"),
              ("whole_page", ((lhr.get("fullPageScreenshot") or {}).get("screenshot") or {}).get("data"), "whole-page")]
    for key, data, label in wanted:
        if not isinstance(data, str) or not data.startswith("data:image/") or ";base64," not in data:
            continue
        kind = data[len("data:image/"):data.index(";")]
        ext = {"jpeg": "jpg", "png": "png", "webp": "webp"}.get(kind)
        if not ext:
            continue
        path = os.path.join(out, "%s-%s-%s.%s" % (name, form, label, ext))
        try:
            with open(path, "wb") as f:
                f.write(base64.b64decode(data.split(",", 1)[1]))
            made[key] = path
        except (OSError, ValueError):
            continue
    return made


def cut_into_pieces(picture, width, height, screen_height, browser, prefix, workers=4):
    """Cut a saved whole-page picture into screen-high pieces with Chrome on this computer.

    Each piece is a local page that shows the picture moved up by the piece's offset, photographed at the screen's size.
    Chrome is started with a new, empty profile and every web address blocked, so it opens nothing but the saved
    picture. Returns the pieces in order, with the part of the page each one covers."""
    folder = os.path.dirname(os.path.abspath(picture))
    tops = list(range(0, height, screen_height))

    def one(i, top):
        tall = min(screen_height, height - top)
        shot = "%s-piece-%02d.png" % (prefix, i + 1)
        # The page that shows the piece, and Chrome's profile, live in a temporary folder that is removed afterwards.
        with tempfile.TemporaryDirectory(prefix="shop-window-pieces.") as work:
            page = os.path.join(work, "piece.html")
            with open(os.path.join(work, "piece.html"), "w", encoding="utf-8") as f:
                f.write('<!doctype html><html><head><style>html,body{margin:0;padding:0;overflow:hidden;background:#fff}'
                        'img{position:absolute;left:0;top:-%dpx;width:%dpx;height:%dpx;display:block}</style></head>'
                        '<body><img src="%s" alt=""></body></html>' % (top, width, height,
                                                                      html.escape(pathlib.Path(picture).resolve().as_uri())))
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                            "--host-resolver-rules=MAP * ~NOTFOUND", "--user-data-dir=" + os.path.join(work, "profile"),
                            "--window-size=%d,%d" % (width, tall), "--screenshot=" + shot,
                            pathlib.Path(page).resolve().as_uri()],
                           check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"path": shot, "from_px": top, "to_px": top + tall} if os.path.isfile(shot) else None

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        done = list(pool.map(lambda pair: one(*pair), enumerate(tops)))
    return [p for p in done if p]


def picture_pieces(lhr, pictures, browser, out, name, form):
    """The whole-page picture's size, whether the page was taller than Lighthouse could picture, and the pieces."""
    shot = (lhr.get("fullPageScreenshot") or {}).get("screenshot") or {}
    width, height = shot.get("width"), shot.get("height")
    if not pictures.get("whole_page") or not isinstance(width, int) or not isinstance(height, int):
        return {}
    screen = ((lhr.get("configSettings") or {}).get("screenEmulation") or {}).get("height") or (823 if form == "mobile" else 940)
    info = {"whole_page_size": {"width": width, "height": height, "cut_short": height >= WHOLE_PAGE_LIMIT}}
    if info["whole_page_size"]["cut_short"]:
        info["whole_page_note"] = ("The page is taller than the %d pixels Lighthouse can picture, so the end of the page "
                                   "is not in the picture." % WHOLE_PAGE_LIMIT)
    if not browser:
        info["pieces_note"] = "No Chrome was found here, so the whole-page picture was not cut into pieces."
        return info
    try:
        info["pieces"] = cut_into_pieces(pictures["whole_page"], width, height, int(screen), browser,
                                         os.path.join(out, "%s-%s" % (name, form)))
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
        info["pieces_note"] = "The whole-page picture could not be cut into pieces here (%s)." % type(e).__name__
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--out", required=True, help="a scratch folder outside any project; created if missing")
    ap.add_argument("--name", required=True, help="a short name for the page, such as home or product")
    ap.add_argument("--runs", type=int, default=3, help="Lighthouse runs per form; the middle one is kept (default 3)")
    ap.add_argument("--forms", default="mobile,desktop")
    ap.add_argument("--allow-pagespeed", action="store_true",
                    help="allow Google's PageSpeed Insights service (sends the page's public address to Google)")
    a = ap.parse_args()

    have_cli = shutil.which("lighthouse") is not None
    browser = find_browser()
    if not have_cli and not a.allow_pagespeed:
        print(json.dumps({"stopped": "no-way-to-measure", "say": [
            "Lighthouse is not installed here, and PageSpeed Insights was not allowed.",
            "Either ask the person whether Google's PageSpeed Insights may be used (it sends the page's public address to Google) "
            "and run again with --allow-pagespeed, or mark the speed checks Unavailable. Do not install anything without asking."]},
            indent=1))
        return 3
    os.makedirs(a.out, exist_ok=True)
    results = []
    for form in [f.strip() for f in a.forms.split(",") if f.strip() in ("mobile", "desktop")]:
        psi = None
        if a.allow_pagespeed:
            try:
                psi = run_pagespeed(a.url, form)
            except RuntimeError as e:
                psi = {"error": str(e)}
        runs, source = [], None
        if have_cli:
            source = "Lighthouse on this computer"
            for i in range(max(1, a.runs)):
                try:
                    lhr = run_lighthouse(a.url, form, browser)
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, ValueError) as e:
                    sys.stderr.write("  %s run %d did not finish (%s)\n" % (form, i + 1, type(e).__name__))
                    continue
                perf = (lhr["categories"]["performance"].get("score") or 0) * 100
                runs.append((perf, lhr))
                sys.stderr.write("  %s run %d: performance %d\n" % (form, i + 1, perf))
        if not runs and psi and "lighthouseResult" in psi:
            source = "Google PageSpeed Insights (Lighthouse run by Google)"
            lhr = psi["lighthouseResult"]
            runs.append(((lhr["categories"]["performance"].get("score") or 0) * 100, lhr))
        if not runs:
            s = {"url": a.url, "form": form, "measured_with": None,
                 "error": (psi or {}).get("error") or "Lighthouse did not finish. Check the page opens in Chrome, then try again."}
        else:
            in_order = [round(r[0]) for r in runs]
            runs.sort(key=lambda r: r[0])
            perf, lhr = runs[len(runs) // 2]
            with open(os.path.join(a.out, "%s-%s.lighthouse.json" % (a.name, form)), "w", encoding="utf-8") as f:
                json.dump(lhr, f)
            s = summarise(lhr, a.url, form, source)
            s["performance_all_runs"] = in_order
            s["pictures"] = save_pictures(lhr, a.out, a.name, form)
            s["pictures"].update(picture_pieces(lhr, s["pictures"], browser, a.out, a.name, form))
        if psi and "error" not in psi:
            s["real_visitors"] = field(psi.get("loadingExperience"), "this page") or field(psi.get("originLoadingExperience"), "the whole site")
            if s["real_visitors"] is None:
                s["real_visitors_note"] = "Google has too few real visits to this page and site to report Core Web Vitals."
        elif psi:
            s["real_visitors_note"] = psi["error"]
        else:
            s["real_visitors_note"] = "Not fetched: PageSpeed Insights was not allowed, so there are no real-visitor figures."
        with open(os.path.join(a.out, "%s-%s.summary.json" % (a.name, form)), "w", encoding="utf-8") as f:
            json.dump(s, f, indent=1)
        results.append(s)
    print(json.dumps({"page": a.name, "results": results}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
