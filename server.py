#!/usr/bin/env python3
"""Serve the flight history screensaver. Standard library only.

    python3 server.py                                  # this computer only, http://127.0.0.1:8770/
    python3 server.py --bind 0.0.0.0 --allow 192.168.1.50   # and one TV on the LAN
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB, DATA = ROOT / "web", ROOT / "data"
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json",
         ".ttf": "font/ttf", ".jpg": "image/jpeg"}
FILES = {"/": WEB / "index.html", "/world.js": WEB / "world.js",
         "/flights.json": DATA / "flights.json", "/airlines.json": DATA / "airlines.json"}
FOLDERS = {"/fonts/": (WEB / "fonts", {".ttf"}), "/photos/": (DATA / "photos", {".jpg", ".json"})}


def find(path):
    """The file behind a URL, or None. Only known files, and only plain names inside known folders."""
    if path in FILES:
        return FILES[path]
    for prefix, (folder, kinds) in FOLDERS.items():
        name = path[len(prefix):]
        if path.startswith(prefix) and name == Path(name).name and Path(name).suffix in kinds and name != "removed.json":
            return folder / name
    return None


def handler(allowed):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.client_address[0] not in allowed:
                return self.reply(403, b"This screen is not on the --allow list\n", "text/plain")
            f = find(self.path.split("?")[0])
            if not f or not f.is_file():
                return self.reply(404, b"", "text/plain")
            self.reply(200, f.read_bytes(), TYPES[f.suffix])

        def reply(self, code, body, kind):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Handler


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--allow", nargs="*", default=[], metavar="IP", help="screens that may load the page, besides this computer")
    a = p.parse_args()
    print(f"Flight history on http://{a.bind}:{a.port}/  (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer((a.bind, a.port), handler({"127.0.0.1", *a.allow})).serve_forever()
    except KeyboardInterrupt:
        pass
