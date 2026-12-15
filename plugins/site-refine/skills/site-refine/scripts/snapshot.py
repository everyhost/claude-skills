#!/usr/bin/env python3
"""snapshot.py - record what a site's pages say to search engines and AI tools.

Crawls a live site (or a local preview) slowly and saves, for each page: status,
canonical, title, meta description, robots, hreflang, headings, JSON-LD schema,
internal links and anchor text, images and alt text, text blocks and the on-page
keyword phrases. Standard library only. It only reads; it never changes a site.

Live site (finds pages from sitemap.xml, else by following links):
  python3 snapshot.py https://example.co.uk --out site-refine/baseline/pages.json

Local preview of a proposal (fetches exactly the same pages as the baseline):
  python3 snapshot.py http://localhost:4174 --out site-refine/proposals/a-polish/check/pages.json \
      --paths-from site-refine/baseline/pages.json --site-host example.co.uk
"""
import argparse
import collections
import datetime
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; site-refine/1.0)"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
SKIP_TEXT = {"script", "style", "noscript", "template", "svg", "iframe", "object"}
BLOCKS = {"p", "li", "blockquote", "dd", "dt", "summary", "td", "th", "figcaption",
          "caption", "address", "legend", "label", "button"}
CONTAINERS = {"div", "section", "article", "main", "header", "footer", "aside", "nav",
              "form", "fieldset", "details", "figure", "body", "ul", "ol", "dl", "table",
              "tr", "tbody", "thead", "picture"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
SKIP_EXT = re.compile(r"\.(pdf|jpe?g|png|gif|webp|avif|svg|ico|zip|mp4|mov|webm|mp3|css|js|xml|txt|json|docx?|xlsx?)$", re.I)
STOP = set("""a about above after again against all am an and any are as at be because been
before being below between both but by can could did do does doing down during each few for
from further had has have having he her here hers him his how i if in into is it its itself
just me more most my no nor not now of off on once only or other our ours out over own same
she should so some such than that the their theirs them then there these they this those
through to too under until up very was we were what when where which while who whom why will
with you your yours us get got also may new one two use using via per etc""".split())


SOFT = "\x00"  # marks a tag boundary inside text: becomes a space only between two word characters


def norm_space(s):
    s = re.sub(r"(?<=\w)\x00+(?=\w)", " ", s or "")
    return re.sub(r"\s+", " ", s.replace(SOFT, "")).strip()


def fetch(url, timeout=25):
    """Return dict with status, final_url, headers, text, bytes, ms."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*;q=0.8"})
    t0 = time.time()
    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
        status, final_url, headers, raw = resp.status, resp.geturl(), resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        status, final_url, headers, raw = e.code, e.geturl() or url, e.headers, e.read() or b""
    except Exception as e:  # network error, timeout, bad TLS
        return {"status": 0, "final_url": url, "headers": {}, "text": "", "bytes": 0,
                "ms": int((time.time() - t0) * 1000), "error": str(e)}
    if (headers.get("Content-Encoding") or "").lower() == "gzip":
        try:
            raw = gzip.decompress(raw)
        except OSError:
            pass
    charset = headers.get_content_charset() or "utf-8"
    text = raw.decode(charset, errors="replace")
    keep = {k.lower(): v for k, v in headers.items()
            if k.lower() in ("x-robots-tag", "content-type", "cache-control", "content-length",
                             "location", "server", "last-modified")}
    return {"status": status, "final_url": final_url, "headers": keep, "text": text,
            "bytes": len(raw), "ms": int((time.time() - t0) * 1000)}


def file_of(src):
    if not src:
        return ""
    path = urllib.parse.urlparse(src).path
    return os.path.basename(path)


class PageParser(HTMLParser):
    def __init__(self, page_url, internal_hosts):
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.internal_hosts = internal_hosts
        self.stack = []          # open elements: dicts
        self.skip_depth = 0
        self.in_title = False
        self.title = ""
        self.meta = {}
        self.og = {}
        self.canonical = None
        self.hreflang = []
        self.lang = None
        self.headings = []
        self.links = []
        self.images = []
        self.blocks = []
        self.jsonld_raw = []
        self._jsonld_buf = None
        self.last_heading = ""
        self.picture_types = None

    # ---- helpers
    def _hidden_reason(self, attrs):
        if "hidden" in attrs:
            return "hidden attribute"
        style = (attrs.get("style") or "").replace(" ", "").lower()
        if "display:none" in style or "visibility:hidden" in style:
            return "inline style"
        classes = (attrs.get("class") or "").split()
        if "hidden" in classes or "sr-only" in classes or "invisible" in classes:
            return "class " + " ".join(c for c in classes if c in ("hidden", "sr-only", "invisible"))
        return None

    def _parent(self, key):
        for f in reversed(self.stack):
            if f.get(key):
                return f.get(key)
        return None

    def _text_frame(self):
        for f in reversed(self.stack):
            if f["buf"] is not None:
                return f
        return None

    def _close_frame(self, f):
        tag = f["tag"]
        if f.get("link") is not None:
            link = f["link"]
            link["text"] = norm_space("".join(link.pop("parts")))
            self.links.append(link)
        if f["buf"] is None:
            return
        text = norm_space("".join(f["buf"]))
        if not text:
            return
        if tag in HEADINGS:
            self.headings.append({"level": int(tag[1]), "text": text,
                                  "hidden": f["hidden"]})
            self.last_heading = text
        else:
            self.blocks.append({"text": text, "words": len(text.split()), "tag": tag,
                                "heading": self.last_heading, "hidden": f["hidden"],
                                "collapsed": bool(f["collapsed"])})

    # ---- parser callbacks
    def handle_starttag(self, tag, attrs_list):
        attrs = {k.lower(): (v if v is not None else "") for k, v in attrs_list}
        if tag == "html":
            self.lang = attrs.get("lang")
        if tag == "title" and not self.stack_has("svg"):
            self.in_title = True
        if tag == "meta":
            name = (attrs.get("name") or "").lower()
            prop = (attrs.get("property") or "").lower()
            if name:
                self.meta[name] = attrs.get("content", "")
            if prop.startswith("og:"):
                self.og[prop] = attrs.get("content", "")
        if tag == "link":
            rel = (attrs.get("rel") or "").lower().split()
            if "canonical" in rel:
                self.canonical = urllib.parse.urljoin(self.page_url, attrs.get("href", ""))
            if "alternate" in rel and attrs.get("hreflang"):
                self.hreflang.append({"lang": attrs.get("hreflang"),
                                      "href": urllib.parse.urljoin(self.page_url, attrs.get("href", ""))})
        if tag == "script" and (attrs.get("type") or "").lower() == "application/ld+json":
            self._jsonld_buf = []
        if tag == "source" and self.picture_types is not None:
            t = attrs.get("type") or ""
            if not t:
                ss = attrs.get("srcset", "").lower()
                t = "image/avif" if ".avif" in ss else "image/webp" if ".webp" in ss else ""
            if t:
                self.picture_types.append(t)
        if tag == "img":
            src = attrs.get("src") or attrs.get("data-src") or ""
            self.images.append({
                "src": urllib.parse.urljoin(self.page_url, src) if src else "",
                "file": file_of(src),
                "alt": attrs.get("alt") if "alt" in attrs else None,
                "width": attrs.get("width"), "height": attrs.get("height"),
                "loading": attrs.get("loading"), "decoding": attrs.get("decoding"),
                "fetchpriority": attrs.get("fetchpriority"),
                "srcset": attrs.get("srcset"),
                "in_picture": self.picture_types is not None,
                "picture_types": list(self.picture_types or []),
                "hidden": self._parent("hidden"),
            })
            # alt text inside a link counts as its anchor text
            for f in reversed(self.stack):
                if f.get("link") is not None:
                    f["link"]["parts"].append(" " + (attrs.get("alt") or "") + " ")
                    break
        if tag in VOID:
            if tag == "br":
                self._boundary(" ")
            return
        if tag not in BLOCKS and tag not in HEADINGS and tag not in CONTAINERS:
            self._boundary(SOFT)
        else:
            self._link_space()
        # implicit closes for <p>, <li>, <dt>, <dd>
        if tag in ("p", "li", "dt", "dd"):
            for i in range(len(self.stack) - 1, -1, -1):
                t = self.stack[i]["tag"]
                if t == tag or (tag in ("dt", "dd") and t in ("dt", "dd")):
                    self._pop_to(i)
                    break
                if t in CONTAINERS or t in BLOCKS or t in HEADINGS:
                    break
        if tag == "picture":
            self.picture_types = []
        hidden = self._parent("hidden") or self._hidden_reason(attrs)
        collapsed = self._parent("collapsed") or (tag == "details" and "open" not in attrs)
        frame = {"tag": tag, "hidden": hidden, "collapsed": collapsed, "buf": None}
        if tag in SKIP_TEXT:
            self.skip_depth += 1
        elif tag in BLOCKS or tag in HEADINGS or tag in CONTAINERS:
            frame["buf"] = []
        if tag == "a" and attrs.get("href"):
            href = urllib.parse.urljoin(self.page_url, attrs["href"])
            p = urllib.parse.urlparse(href)
            internal = p.scheme in ("http", "https") and p.netloc.lower() in self.internal_hosts
            frame["link"] = {"href": href.split("#")[0], "path": path_key(href) if internal else None,
                             "internal": internal, "parts": [], "hidden": hidden,
                             "rel": attrs.get("rel")}
        self.stack.append(frame)

    def stack_has(self, tag):
        return any(f["tag"] == tag for f in self.stack)

    def _pop_to(self, i):
        while len(self.stack) > i:
            f = self.stack.pop()
            if f["tag"] in SKIP_TEXT:
                self.skip_depth -= 1
            if f["tag"] == "picture":
                self.picture_types = None
            self._close_frame(f)

    def _boundary(self, ch):
        if self.skip_depth or self.in_title:
            return
        f = self._text_frame()
        if f is not None:
            f["buf"].append(ch)
        for fr in reversed(self.stack):
            if fr.get("link") is not None:
                fr["link"]["parts"].append(ch)
                break

    def _link_space(self):
        for fr in reversed(self.stack):
            if fr.get("link") is not None:
                fr["link"]["parts"].append(" ")
                break

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag not in BLOCKS and tag not in HEADINGS and tag not in CONTAINERS and tag not in VOID:
            self._boundary(SOFT)
        elif tag not in VOID:
            self._link_space()
        if tag == "script" and self._jsonld_buf is not None:
            self.jsonld_raw.append("".join(self._jsonld_buf))
            self._jsonld_buf = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                self._pop_to(i)
                return

    def handle_data(self, data):
        if self._jsonld_buf is not None:
            self._jsonld_buf.append(data)
            return
        if self.in_title:
            self.title += data
            return
        if self.skip_depth:
            return
        for f in reversed(self.stack):
            if f.get("link") is not None:
                f["link"]["parts"].append(data)
                break
        f = self._text_frame()
        if f is not None:
            f["buf"].append(data)

    def close(self):
        super().close()
        self._pop_to(0)


def path_key(url):
    p = urllib.parse.urlparse(url)
    path = p.path or "/"
    return path + ("?" + p.query if p.query else "")


def schema_types(obj, out):
    if isinstance(obj, dict):
        t = obj.get("@type")
        if isinstance(t, list):
            out.extend(str(x) for x in t)
        elif t:
            out.append(str(t))
        for v in obj.values():
            schema_types(v, out)
    elif isinstance(obj, list):
        for v in obj:
            schema_types(v, out)
    return out


def tokens(text):
    return re.findall(r"[a-z0-9£][a-z0-9'’\-]*", text.lower().replace("’", "'"))


def keyword_phrases(fields, top=12):
    """fields: list of (text, weight). Returns [[phrase, score], ...]."""
    score = collections.Counter()
    for text, weight in fields:
        toks = tokens(text)
        for n in (1, 2, 3):
            for i in range(len(toks) - n + 1):
                gram = toks[i:i + n]
                if gram[0] in STOP or gram[-1] in STOP:
                    continue
                if all(g.isdigit() for g in gram):
                    continue
                if n == 1 and (len(gram[0]) < 4):
                    continue
                score[" ".join(gram)] += weight * (1.6 if n > 1 else 1.0)
    out = []
    for phrase, s in score.most_common(top * 4):
        if any(phrase != p and phrase in p and s <= sc * 1.2 for p, sc in out):
            continue
        out.append((phrase, round(s, 1)))
        if len(out) >= top:
            break
    return [list(x) for x in out]


def parse_page(url, res, internal_hosts):
    pp = PageParser(res["final_url"] or url, internal_hosts)
    try:
        pp.feed(res["text"])
        pp.close()
    except Exception as e:  # badly broken HTML
        return {"error": "parse failed: %s" % e}
    schema, errors = [], []
    for raw in pp.jsonld_raw:
        try:
            schema.append(json.loads(raw))
        except ValueError as e:
            errors.append("JSON-LD does not parse: %s" % e)
    schema_norm = json.dumps(schema, sort_keys=True, ensure_ascii=False)
    h = lambda lvl: [x["text"] for x in pp.headings if x["level"] == lvl]
    body_words = sum(b["words"] for b in pp.blocks)
    title = norm_space(pp.title)
    warnings = list(errors)
    if body_words < 60 and re.search(r"<script[^>]+src=", res["text"], re.I):
        warnings.append("Very little text in the HTML: the content probably needs JavaScript to appear, "
                        "so search engines and AI tools may not see it.")
    if len(h(1)) != 1:
        warnings.append("%d H1 headings (normally exactly one)." % len(h(1)))
    kw_fields = [(title, 5), (" ".join(h(1)), 4), (" ".join(h(2)), 2),
                 (pp.meta.get("description", ""), 2), (" ".join(b["text"] for b in pp.blocks), 1)]
    return {
        "url": url, "final_url": res["final_url"], "status": res["status"],
        "redirected": path_key(res["final_url"]) != path_key(url),
        "fetch_ms": res["ms"], "html_bytes": res["bytes"], "headers": res["headers"],
        "lang": pp.lang, "title": title,
        "meta_description": norm_space(pp.meta.get("description")) if "description" in pp.meta else None,
        "meta_robots": pp.meta.get("robots"), "canonical": pp.canonical,
        "hreflang": sorted(pp.hreflang, key=lambda x: x["lang"]), "og": pp.og,
        "headings": pp.headings, "h1": h(1), "h2": h(2), "h3": h(3),
        "schema": schema, "schema_types": sorted(set(schema_types(schema, []))),
        "schema_hash": hashlib.sha256(schema_norm.encode()).hexdigest()[:16] if schema else None,
        "links": pp.links,
        "internal_links": sorted({(l["path"], l["text"]) for l in pp.links if l["internal"]}),
        "external_links": len([l for l in pp.links if not l["internal"]]),
        "images": pp.images, "blocks": pp.blocks, "word_count": body_words,
        "keywords": keyword_phrases(kw_fields),
        "warnings": warnings,
    }


def sitemap_urls(base, robots_txt, host_ok, limit_maps=6):
    found, queue, seen = [], [], set()
    for line in robots_txt.splitlines():
        if line.lower().startswith("sitemap:"):
            queue.append(line.split(":", 1)[1].strip())
    queue.append(urllib.parse.urljoin(base, "/sitemap.xml"))
    while queue and len(seen) < limit_maps:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        res = fetch(sm)
        if res["status"] != 200 or "<" not in res["text"]:
            continue
        try:
            root = ET.fromstring(res["text"].encode("utf-8", "replace"))
        except ET.ParseError:
            continue
        for el in root.iter():
            if el.tag.endswith("loc") and el.text:
                loc = el.text.strip()
                if root.tag.endswith("sitemapindex"):
                    queue.append(loc)
                elif host_ok(loc):
                    found.append(loc)
        time.sleep(0.5)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base_url", help="https://example.co.uk or http://localhost:4174")
    ap.add_argument("--out", required=True, help="where to write pages.json")
    ap.add_argument("--max-pages", type=int, default=30)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1)")
    ap.add_argument("--paths", help="comma-separated paths to fetch instead of discovering, e.g. /,/about/")
    ap.add_argument("--paths-from", help="fetch the same pages as this earlier pages.json")
    ap.add_argument("--site-host", help="production host, so its absolute links count as internal")
    ap.add_argument("--save-html", help="folder to save each page's raw HTML (for the backup)")
    a = ap.parse_args()

    base = a.base_url.rstrip("/")
    if not re.match(r"^https?://", base):
        base = "https://" + base
    bhost = urllib.parse.urlparse(base).netloc.lower()
    hosts = {bhost}
    for h in (bhost, (a.site_host or "").lower()):
        if h:
            hosts |= {h, h[4:] if h.startswith("www.") else "www." + h}
    hosts.discard("")
    host_ok = lambda u: urllib.parse.urlparse(u).netloc.lower() in hosts

    if a.paths_from:
        with open(a.paths_from) as f:
            prev = json.load(f)
        paths = list(prev["pages"].keys())
        discovery = "paths-from " + a.paths_from
        if not a.site_host:
            hosts.add(prev.get("site_host", ""))
    elif a.paths:
        paths = [p.strip() for p in a.paths.split(",") if p.strip()]
        discovery = "given paths"
    else:
        paths, discovery = None, None

    rp = None
    robots_txt = ""
    local = bhost.startswith(("localhost", "127.0.0.1", "[::1]")) or bhost.endswith((".localhost", ".test"))
    if not local:
        r = fetch(base + "/robots.txt")
        robots_txt = r["text"] if r["status"] == 200 else ""
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robots_txt.splitlines())
        time.sleep(a.delay)

    queue = []
    if paths is None:
        locs = sitemap_urls(base, robots_txt, host_ok) if not local else []
        if locs:
            discovery = "sitemap"
            queue = ["/"] + [path_key(u) for u in locs]
        else:
            discovery = "followed links"
            queue = ["/"]
    else:
        queue = list(paths)

    pages, seen, order = {}, set(), []
    follow = discovery == "followed links"
    while queue and len(pages) < (len(paths) if paths else a.max_pages):
        p = queue.pop(0)
        if p in seen or SKIP_EXT.search(p.split("?")[0]):
            continue
        seen.add(p)
        url = base + p
        if rp is not None and not rp.can_fetch(UA, url):
            pages[p] = {"url": url, "status": None, "skipped": "blocked by robots.txt"}
            continue
        res = fetch(url)
        sys.stderr.write("  %s %s (%d ms)\n" % (res["status"], p, res["ms"]))
        if res.get("error"):
            pages[p] = {"url": url, "status": 0, "error": res["error"]}
        elif "html" not in (res["headers"].get("content-type") or "text/html"):
            pages[p] = {"url": url, "status": res["status"], "skipped": "not HTML"}
        else:
            rec = parse_page(url, res, hosts)
            pages[p] = rec
            if a.save_html:
                os.makedirs(a.save_html, exist_ok=True)
                name = re.sub(r"[^A-Za-z0-9._-]+", "_", p.strip("/")) or "index"
                with open(os.path.join(a.save_html, name + ".html"), "w") as f:
                    f.write(res["text"])
            if follow:
                for l in rec.get("links", []):
                    if l["internal"] and l["path"] and l["path"] not in seen and "?" not in l["path"]:
                        queue.append(l["path"])
        order.append(p)
        if queue:
            time.sleep(a.delay)

    site_fields = []
    for rec in pages.values():
        if rec.get("title"):
            site_fields += [(rec["title"], 5), (" ".join(rec.get("h1", [])), 4), (" ".join(rec.get("h2", [])), 2)]
    out = {
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "base_url": base, "site_host": (a.site_host or bhost).lower(),
        "discovery": discovery, "pages_crawled": len(pages),
        "site_keywords": keyword_phrases(site_fields, top=20),
        "pages": pages,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    ok = sum(1 for r in pages.values() if r.get("status") == 200)
    print("Saved %d pages (%d OK) to %s, found by %s." % (len(pages), ok, a.out, discovery))
    for p, r in pages.items():
        for w in r.get("warnings", []):
            print("  warning %s: %s" % (p, w))


if __name__ == "__main__":
    main()
