#!/usr/bin/env python3
"""citability.py - predict which passages AI tools are most likely to quote.

Reads a pages.json from snapshot.py and scores every text block for the things
ChatGPT, Perplexity, Gemini and Google AI Overviews tend to lift: self-contained
40-120 word answers, definitions, numbers and prices, FAQ answers, and passages
that name the brand or the page's main topic. It is a prediction only. Stage 2 of
site-refine confirms it by checking the AI tools in the browser.

Also writes a starter ai-citations.json listing the queries to check, ready for
the browser results to be filled in.

  python3 citability.py --pages site-refine/baseline/pages.json \
      --out site-refine/baseline/citability.json \
      --checks-out site-refine/baseline/ai-citations.json
"""
import argparse
import datetime
import json
import os
import re

DEF = re.compile(r"^[A-Z0-9][\w\s&'’().,/-]{0,70}?\b(is|are|means|refers to|offers|provides|"
                 r"specialises in|specializes in|helps|lets you|costs?|includes?)\b")
PRONOUN_START = re.compile(r"^(it|this|that|they|these|those|he|she|here|there)\b", re.I)
NUMBER = re.compile(r"(£\s?\d|\d+(\.\d+)?\s?(%|percent|per cent|mins?|minutes|hours?|days?|years?|ms|gb|tb|mb|mbps|kg|m\b|mm|cm))|"
                    r"\b(19|20)\d\d\b|\b\d{2,}\b", re.I)


def brand_of(data):
    for rec in data["pages"].values():
        for obj in rec.get("schema") or []:
            for o in (obj.get("@graph", [obj]) if isinstance(obj, dict) else []):
                if isinstance(o, dict) and o.get("@type") in ("Organization", "LocalBusiness", "Corporation") and o.get("name"):
                    return str(o["name"])
        og = (rec.get("og") or {}).get("og:site_name")
        if og:
            return og
    home = data["pages"].get("/") or next(iter(data["pages"].values()), {})
    title = home.get("title") or ""
    parts = re.split(r"\s[|\-–—:]\s", title)
    return parts[-1].strip() if len(parts) > 1 else parts[0].strip()


def faq_answers(rec):
    out = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("@type") == "Question":
                ans = o.get("acceptedAnswer") or {}
                if isinstance(ans, dict) and ans.get("text"):
                    out.append((str(o.get("name", "")), re.sub(r"<[^>]+>", " ", str(ans["text"]))))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(rec.get("schema") or [])
    return out


def loose(s):
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", re.sub(r"[^\w£%\s]", " ", s)).strip()


def score_block(b, brand, topics, faq_loose):
    text, words = b["text"], b["words"]
    s, why = 0, []
    if 40 <= words <= 120:
        s += 3; why.append("self-contained length (%d words)" % words)
    elif 25 <= words < 40 or 120 < words <= 180:
        s += 1; why.append("usable length (%d words)" % words)
    if DEF.search(text):
        s += 2; why.append("reads as a definition or direct answer")
    if NUMBER.search(text):
        s += 2; why.append("has a number, price or date")
    if b.get("heading", "").strip().endswith("?"):
        s += 3; why.append("answers the question in its heading")
    lt = loose(text)
    if any(lt[:120] in fa or fa[:120] in lt for fa in faq_loose if fa):
        s += 3; why.append("is an answer in the FAQPage schema")
    if brand and brand.lower() in text.lower():
        s += 1; why.append("names the brand")
    hits = [t for t in topics if t in text.lower()]
    if hits:
        s += 1; why.append("mentions a main topic (%s)" % hits[0])
    if PRONOUN_START.match(text):
        s -= 2; why.append("starts with a pronoun, so it reads badly out of context")
    if b.get("hidden"):
        why.append("NOTE: hidden in the HTML (%s)" % b["hidden"])
    return s, why


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--checks-out", help="starter ai-citations.json for the browser checks")
    ap.add_argument("--brand", help="brand name, if the guess from the schema is wrong")
    ap.add_argument("--top", type=int, default=40, help="how many passages to keep")
    a = ap.parse_args()

    data = json.load(open(a.pages))
    brand = a.brand or brand_of(data)
    topics = [k for k, _ in data.get("site_keywords", [])[:8] if len(k) > 3]
    passages = []
    for path, rec in data["pages"].items():
        if rec.get("status") != 200:
            continue
        faq = faq_answers(rec)
        faq_loose = [loose(t) for _, t in faq]
        seen = set()
        for b in rec.get("blocks", []):
            if b["words"] < 15 or b["text"] in seen:
                continue
            seen.add(b["text"])
            s, why = score_block(b, brand, topics, faq_loose)
            if s >= 4:
                passages.append({"page": path, "score": s, "text": b["text"],
                                 "heading": b.get("heading", ""), "why": why})
    passages.sort(key=lambda p: -p["score"])
    passages = passages[:a.top]

    queries = [brand, "what is " + brand, brand + " reviews"]
    for t in topics[:5]:
        queries.append(t if "uk" in t.split() else t + " UK")
        queries.append("best %s" % t)
    for rec in data["pages"].values():
        for q, _ in faq_answers(rec)[:3]:
            if q and q not in queries:
                queries.append(q)
    uniq = {}
    for q in queries:
        if q and q.lower() not in uniq:
            uniq[q.lower()] = q
    queries = list(uniq.values())[:20]

    out = {"generated": datetime.datetime.now().isoformat(timespec="seconds"),
           "brand": brand, "topics": topics, "passages": passages,
           "note": "Prediction only. Confirm in the AI tools; answers change from run to run."}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print("Brand: %s. Kept %d likely-to-be-quoted passages in %s." % (brand, len(passages), a.out))
    for p in passages[:5]:
        print("  [%d] %s: %s..." % (p["score"], p["page"], p["text"][:90]))

    if a.checks_out:
        engines = ["ChatGPT", "Perplexity", "Google AI Overviews", "Gemini"]
        checks = {"brand": brand, "site_host": data.get("site_host"),
                  "how": "For each query and engine: search, read the answer, and record whether "
                         "the site is cited or quoted, the exact wording used and which page it "
                         "came from. Read-only. Stop at any sign-in, captcha or block page and set "
                         "checked to false with the reason.",
                  "results": [{"engine": e, "query": q, "checked": None, "site_cited": None,
                               "quoted_text": "", "page": "", "note": ""}
                              for q in queries for e in engines]}
        if not os.path.exists(a.checks_out):
            json.dump(checks, open(a.checks_out, "w"), indent=1, ensure_ascii=False)
            print("Starter check list (%d queries x %d engines) in %s" % (len(queries), len(engines), a.checks_out))
        else:
            print("Kept the existing %s (not overwritten)." % a.checks_out)


if __name__ == "__main__":
    main()
