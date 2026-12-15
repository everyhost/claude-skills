#!/usr/bin/env python3
"""serve.py - serve a static site folder locally with clean URLs.

/about finds about, about.html or about/index.html, the way most live servers do.
Use it for mirror-mode proposals and for static build folders (dist/). Add --gzip so pages
are compressed the way a live server does it (otherwise local phone speed scores come out
lower than live). Serve the unchanged site and every proposal the same way. Start it with
preview_start (add an entry to .claude/launch.json), for example:

  {"name": "a-polish", "runtimeExecutable": "python3",
   "runtimeArgs": ["/full/path/to/site-refine/scripts/serve.py", "site-refine/proposals/a-polish", "--port", "4174", "--gzip"],
   "port": 4174}
"""
import argparse
import functools
import gzip
import http.server
import os
import urllib.parse


def resolve(root, url_path):
    """Return the file to serve for a URL path, or None."""
    path = urllib.parse.unquote(urllib.parse.urlparse(url_path).path)
    rel = os.path.normpath(path.lstrip("/"))
    if rel.startswith(".."):
        return None
    base = os.path.join(root, rel) if rel != "." else root
    for cand in (base, base + ".html", os.path.join(base, "index.html")):
        if os.path.isfile(cand):
            return cand
    return None


TEXT_TYPES = (".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg", ".xml", ".txt", ".webmanifest", ".map")
_GZ = {}


class Handler(http.server.SimpleHTTPRequestHandler):
    use_gzip = False

    def _send_gzip(self, head_only):
        path = self.translate_path(self.path)
        if not (self.use_gzip and "gzip" in self.headers.get("Accept-Encoding", "")
                and os.path.isfile(path) and path.lower().endswith(TEXT_TYPES)):
            return False
        key = (path, os.path.getmtime(path))
        if key not in _GZ:
            with open(path, "rb") as f:
                _GZ[key] = gzip.compress(f.read(), 6)
        body = _GZ[key]
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)
        return True

    def do_GET(self):
        if not self._send_gzip(False):
            super().do_GET()

    def do_HEAD(self):
        if not self._send_gzip(True):
            super().do_HEAD()

    def translate_path(self, path):
        found = resolve(self.directory, path)
        return found or super().translate_path(path)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--port", type=int, default=4174)
    ap.add_argument("--gzip", action="store_true", help="compress text files like a live server")
    a = ap.parse_args()
    Handler.use_gzip = a.gzip
    root = os.path.abspath(os.path.expanduser(a.folder))
    handler = functools.partial(Handler, directory=root)
    print("Serving %s on http://localhost:%d%s" % (root, a.port, " (gzip on)" if a.gzip else ""), flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", a.port), handler).serve_forever()


if __name__ == "__main__":
    main()
