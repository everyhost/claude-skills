#!/usr/bin/env python3
"""protect.py - lock what already ranks and check that a proposal kept it.

build: turns the baseline snapshot, the citation prediction, the confirmed AI
citations and (optionally) a Google Search Console export into protect.json.
Everything in protect.json is LOCKED.

check: compares a proposal's snapshot against protect.json and lists every
change as FAIL, WARN or INFO. Exits 1 if anything FAILs. Changes the user has
approved (in protect.json "approved_changes") are not counted as fails.

locked-text: prints the locked passages for one page as JSON, for the
browser visibility check in screens.mjs.

  python3 protect.py build --pages baseline/pages.json --citability baseline/citability.json \
      --cited baseline/ai-citations.json [--gsc ~/Downloads/gsc-export] --out baseline/protect.json
  python3 protect.py check --protect baseline/protect.json \
      --pages proposals/a-polish/check/pages.json --out proposals/a-polish/check/protect-check.md
  python3 protect.py locked-text --protect baseline/protect.json --page / > locked-home.json
"""
import argparse
import csv
import datetime
import glob
import io
import json
import os
import re
import sys
import urllib.parse
import zipfile

MIN_WORDS_NO_REMOVE = 5     # text blocks this long or longer must survive
PREDICTED_LOCK_TOP = 15     # lock the top N predicted passages word for word


def ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def loose(s):
    s = (s or "").lower()
    for a, b in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-"), (" ", " ")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", re.sub(r"[^\w£%\s]", " ", s)).strip()


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CF_EMAIL_RE = re.compile(r"\[email(?:\s|&#160;|\u00a0)protected\]", re.I)


def unmask(s):
    """Cloudflare hides email addresses on the live site as '[email protected]' and the real
    address only appears locally. Treat any email address and the placeholder as the same."""
    return EMAIL_RE.sub("EMAIL", CF_EMAIL_RE.sub("EMAIL", s or ""))


def page_path(p):
    """'https://site/about/' or '/about/' -> '/about'."""
    if not p:
        return ""
    path = urllib.parse.urlparse(p).path if "://" in p else p
    return path.rstrip("/") or "/"


def strip_hash(fname):
    """hero-Ab12Cd34.jpg -> hero.jpg (Vite-style build hashes change every build)."""
    return re.sub(r"[-.][A-Za-z0-9_]{8,10}(?=\.[a-z0-9]+$)", "", fname or "").lower()


def stem(fname):
    return os.path.splitext(strip_hash(fname))[0]


def read_gsc(path):
    """Accept a GSC export zip, folder or Pages.csv. Returns {path: row}, [queries]."""
    files = {}
    if os.path.isdir(path):
        for f in glob.glob(os.path.join(path, "*.csv")):
            files[os.path.basename(f).lower()] = open(f, encoding="utf-8-sig").read()
    elif path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith(".csv"):
                    files[os.path.basename(n).lower()] = z.read(n).decode("utf-8-sig")
    else:
        files[os.path.basename(path).lower()] = open(path, encoding="utf-8-sig").read()

    def rows(name_part):
        for n, txt in files.items():
            if name_part in n:
                return list(csv.DictReader(io.StringIO(txt)))
        return []

    def num(v):
        try:
            return float(str(v).replace(",", "").replace("%", ""))
        except ValueError:
            return 0.0

    pages = {}
    for r in rows("pages"):
        url = r.get("Top pages") or r.get("Page") or next(iter(r.values()))
        p = urllib.parse.urlparse(url)
        key = (p.path or "/") + ("?" + p.query if p.query else "")
        pages[key] = {"clicks": num(r.get("Clicks")), "impressions": num(r.get("Impressions")),
                      "position": num(r.get("Position"))}
    queries = []
    for r in rows("queries"):
        q = r.get("Top queries") or r.get("Query") or next(iter(r.values()))
        queries.append({"query": q, "clicks": num(r.get("Clicks")),
                        "impressions": num(r.get("Impressions")), "position": num(r.get("Position"))})
    queries.sort(key=lambda x: -x["clicks"])
    return pages, queries


def build(a):
    data = json.load(open(a.pages))
    pred = json.load(open(a.citability)) if a.citability and os.path.exists(a.citability) else {"passages": []}
    cited = json.load(open(a.cited)) if a.cited and os.path.exists(a.cited) else {"results": []}
    gsc_pages, gsc_queries = read_gsc(a.gsc) if a.gsc else ({}, [])
    ranking_source = "Search Console export" if gsc_pages else "no Search Console data: every page treated as ranking"

    out_pages = {}
    for path, rec in data["pages"].items():
        if rec.get("status") is None and rec.get("skipped"):
            continue
        g = gsc_pages.get(path) or gsc_pages.get(path.rstrip("/")) or gsc_pages.get(path + "/")
        ranks = (g["clicks"] > 0 or g["impressions"] >= 50) if g else (not gsc_pages)
        blocks = rec.get("blocks", [])
        locked = []
        # 1. confirmed AI citations: lock the block that holds the quoted words
        for r in cited.get("results", []):
            q = ws(r.get("quoted_text"))
            if not (r.get("site_cited") and q):
                continue
            if r.get("page") and page_path(r["page"]) != page_path(path):
                continue
            hit = next((b for b in blocks if loose(q)[:80] and loose(q)[:80] in loose(b["text"])), None)
            why = "AI-cited: %s for '%s'" % (r["engine"], r["query"])
            if not hit and r.get("page"):
                # AI tools often reword what they quote: lock the closest passage on that page
                qw = set(loose(q).split())
                best, score = None, 0.0
                for b in blocks:
                    if b.get("words", 0) < 8:
                        continue
                    ov = len(qw & set(loose(b["text"]).split())) / max(len(qw), 1)
                    if ov > score:
                        best, score = b, ov
                if best is not None and score >= 0.5:
                    hit, why = best, why + " (closest passage, %d%% of the quoted words)" % round(score * 100)
            if hit:
                locked.append({"text": hit["text"], "why": why})
        # 2. FAQ answers (heading ends with ?)
        for b in blocks:
            if b.get("heading", "").strip().endswith("?") and b["words"] >= 8:
                locked.append({"text": b["text"], "why": "FAQ answer to '%s'" % b["heading"]})
        # 3. top predicted passages
        for p in pred.get("passages", [])[:PREDICTED_LOCK_TOP]:
            if p["page"] == path:
                locked.append({"text": p["text"], "why": "predicted AI-quotable (score %d)" % p["score"]})
        seen, locked_u = set(), []
        for l in locked:
            if l["text"] not in seen:
                seen.add(l["text"])
                locked_u.append(l)
        out_pages[path] = {
            "status": rec.get("status"),
            "ranks": ranks,
            "search_console": g,
            "canonical": rec.get("canonical"),
            "title": rec.get("title"),
            "meta_description": rec.get("meta_description"),
            "meta_robots": rec.get("meta_robots"),
            "x_robots_tag": (rec.get("headers") or {}).get("x-robots-tag"),
            "hreflang": rec.get("hreflang", []),
            "h1": rec.get("h1", []),
            "h2": rec.get("h2", []),
            "h3": rec.get("h3", []),
            "schema_hash": rec.get("schema_hash"),
            "schema_types": rec.get("schema_types", []),
            "internal_links": rec.get("internal_links", []),
            "images": [{"file": i["file"], "alt": i["alt"]} for i in rec.get("images", []) if i.get("file")],
            "text_blocks": [b["text"] for b in blocks if b["words"] >= MIN_WORDS_NO_REMOVE],
            "locked_text": locked_u,
        }
    out = {"created": datetime.datetime.now().isoformat(timespec="seconds"),
           "base_url": data["base_url"], "site_host": data["site_host"],
           "ranking_source": ranking_source, "top_queries": gsc_queries[:50],
           "approved_changes": [],
           "pages": out_pages}
    if os.path.exists(a.out):
        old = json.load(open(a.out))
        out["approved_changes"] = old.get("approved_changes", [])
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    n_locked = sum(len(p["locked_text"]) for p in out_pages.values())
    print("Locked %d pages and %d word-for-word passages in %s (%s)." % (len(out_pages), n_locked, a.out, ranking_source))


def approved(prot, page, field, detail=None):
    for c in prot.get("approved_changes", []):
        if c.get("page") in (page, "*") and c.get("field") == field and (
                detail is None or not c.get("match") or c["match"] in detail):
            return True
    return False


def check(a):
    prot = json.load(open(a.protect))
    cand = json.load(open(a.pages))
    res = []

    def add(level, page, field, detail):
        if level == "FAIL" and approved(prot, page, field, detail):
            level, detail = "INFO", "approved by the user: " + detail
        res.append({"level": level, "page": page, "field": field, "detail": detail})

    for path, base in prot["pages"].items():
        c = cand["pages"].get(path)
        if not c or c.get("status") != 200:
            if base.get("status") == 200:
                add("FAIL", path, "page", "page missing or not 200 (got %s)" % (c or {}).get("status"))
            continue
        for field in ("canonical", "title", "meta_description"):
            if ws(base.get(field)) != ws(c.get(field)):
                add("FAIL", path, field, "was %r, now %r" % (base.get(field), c.get(field)))
        if ws(base.get("meta_robots")) != ws(c.get("meta_robots")):
            add("FAIL", path, "meta_robots", "was %r, now %r" % (base.get("meta_robots"), c.get("meta_robots")))
        xr = (c.get("headers") or {}).get("x-robots-tag")
        if ws(base.get("x_robots_tag")) != ws(xr):
            add("WARN", path, "x_robots_tag", "header was %r, now %r (often just the local server: check on deploy)"
                % (base.get("x_robots_tag"), xr))
        if base.get("hreflang", []) != c.get("hreflang", []):
            add("FAIL", path, "hreflang", "hreflang tags changed")
        if [ws(x) for x in base.get("h1", [])] != [ws(x) for x in c.get("h1", [])]:
            add("FAIL", path, "h1", "was %r, now %r" % (base.get("h1"), c.get("h1")))
        cand_h2 = [ws(x) for x in c.get("h2", [])]
        for h in base.get("h2", []):
            if ws(h) not in cand_h2:
                add("FAIL" if base.get("ranks") else "WARN", path, "h2", "H2 missing or reworded: %r" % h)
        kept = [ws(h) for h in base.get("h2", []) if ws(h) in cand_h2]
        if kept != [h for h in cand_h2 if h in kept]:
            add("WARN", path, "h2_order", "H2s are in a different order")
        cand_h3 = [ws(x) for x in c.get("h3", [])]
        for h in base.get("h3", []):
            if ws(h) not in cand_h3:
                add("WARN", path, "h3", "H3 missing or reworded: %r" % h)
        if base.get("schema_hash") != c.get("schema_hash"):
            add("FAIL", path, "schema", "JSON-LD schema changed (types were %s, now %s)"
                % (", ".join(base.get("schema_types", [])), ", ".join(c.get("schema_types", []))))
        cand_links = {}
        for p, t in c.get("internal_links", []):
            cand_links.setdefault(p, set()).add(ws(unmask(t)))
        for p, t in base.get("internal_links", []):
            t = unmask(t)
            if p.startswith("/cdn-cgi/"):
                continue  # added by Cloudflare on the live site (email protection), not part of the site
            if p not in cand_links:
                add("FAIL", path, "internal_link", "link to %s (%r) removed" % (p, t))
            elif ws(t) not in cand_links[p]:
                add("WARN", path, "anchor_text", "link to %s: anchor %r no longer used" % (p, t))
        cimgs = []
        for i in c.get("images", []):
            files = [i.get("file") or ""] + [os.path.basename(urllib.parse.urlparse(s.strip().split(" ")[0]).path)
                                             for s in (i.get("srcset") or "").split(",") if s.strip()]
            cimgs.append(({stem(f) for f in files if f}, i.get("alt")))
        for im in base.get("images", []):
            match = [alt for stems, alt in cimgs if stem(im["file"]) in stems]
            if not match:
                add("FAIL", path, "image", "image %s removed (keep the filename as the fallback src)" % im["file"])
            elif ws(im.get("alt")) not in [ws(x) for x in match]:
                add("FAIL", path, "alt_text", "alt text for %s was %r, now %r" % (im["file"], im.get("alt"), match[0]))
        full_ws = ws(unmask(" ".join([b["text"] for b in c.get("blocks", [])] + [h["text"] for h in c.get("headings", [])])))
        full_loose = loose(full_ws)
        for t in base.get("text_blocks", []):
            if loose(unmask(t)) not in full_loose:
                add("FAIL", path, "text_removed", "text no longer on the page: %r" % (t[:120] + ("..." if len(t) > 120 else "")))
        visible_ws = ws(unmask(" ".join(b["text"] for b in c.get("blocks", []) if not b.get("hidden"))))
        for l in base.get("locked_text", []):
            lt = ws(unmask(l["text"]))
            if lt not in full_ws:
                add("FAIL", path, "locked_text", "locked passage changed (%s): %r" % (l["why"], l["text"][:120]))
            elif lt not in visible_ws:
                add("FAIL", path, "locked_hidden", "locked passage is hidden in the HTML (%s): %r" % (l["why"], l["text"][:80]))
        base_files = {stem(i["file"]) for i in base.get("images", [])}
        new_imgs = [i["file"] for i in c.get("images", []) if i.get("file") and stem(i["file"]) not in base_files]
        if new_imgs:
            add("INFO", path, "images_added", ", ".join(sorted(set(new_imgs))[:8]))
    for path in cand["pages"]:
        if path not in prot["pages"]:
            add("INFO", path, "page_added", "new page (not in the baseline)")

    fails = [r for r in res if r["level"] == "FAIL"]
    warns = [r for r in res if r["level"] == "WARN"]
    lines = ["# Locked items check", "",
             "Compared %s against the baseline from %s." % (a.pages, prot["created"]), "",
             "**Result: %s** (%d fail, %d warn, %d info)" % ("PASS" if not fails else "FAIL", len(fails), len(warns),
                                                           len(res) - len(fails) - len(warns)), ""]
    for level in ("FAIL", "WARN", "INFO"):
        rows = [r for r in res if r["level"] == level]
        if rows:
            lines += ["## %s" % level, "", "| Page | What | Detail |", "|---|---|---|"]
            lines += ["| %s | %s | %s |" % (r["page"], r["field"], r["detail"].replace("|", "\\|")) for r in rows]
            lines.append("")
    md = "\n".join(lines)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        open(a.out, "w").write(md)
        json.dump({"pass": not fails, "results": res}, open(os.path.splitext(a.out)[0] + ".json", "w"),
                  indent=1, ensure_ascii=False)
    print("Locked items: %s (%d fail, %d warn)%s" % ("PASS" if not fails else "FAIL", len(fails), len(warns),
                                                    (" - report in " + a.out) if a.out else ""))
    for r in fails[:15]:
        print("  FAIL %s %s: %s" % (r["page"], r["field"], r["detail"][:140]))
    sys.exit(1 if fails else 0)


def locked_text(a):
    prot = json.load(open(a.protect))
    page = prot["pages"].get(a.page, {})
    print(json.dumps([l["text"] for l in page.get("locked_text", [])], ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--pages", required=True)
    b.add_argument("--citability")
    b.add_argument("--cited")
    b.add_argument("--gsc")
    b.add_argument("--out", required=True)
    c = sub.add_parser("check")
    c.add_argument("--protect", required=True)
    c.add_argument("--pages", required=True)
    c.add_argument("--out")
    l = sub.add_parser("locked-text")
    l.add_argument("--protect", required=True)
    l.add_argument("--page", required=True)
    a = ap.parse_args()
    {"build": build, "check": check, "locked-text": locked_text}[a.cmd](a)


if __name__ == "__main__":
    main()
