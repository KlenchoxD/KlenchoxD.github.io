#!/usr/bin/env python3
"""Static host for the local copy of the Kex page, with a /result logger.

The page sends its stage log with navigator.sendBeacon("/result", text). This
server writes each body to results.log, so the run can be read afterwards.
Every file it serves is the copy taken from the site; nothing is changed.

Usage: python3 serve.py [port]     (default 7777)
Then on the PS4 browser open http://<host-ip>:<port>/
"""
import datetime
import http.server
import os
import sys

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7777
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
RESULTS = os.path.join(HERE, "results.log")
ACCESS = os.path.join(HERE, "access.log")


def stamp():
    return datetime.datetime.now().isoformat(timespec="seconds")


def append(path, text):
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)
        f.flush()


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = dict(http.server.SimpleHTTPRequestHandler.extensions_map)
    extensions_map.update({
        ".js": "text/javascript",
        ".ttf": "font/ttf",
        ".bin": "application/octet-stream",
        ".html": "text/html; charset=utf-8",
    })

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        text = body.decode("utf-8", "replace")
        append(RESULTS, f"\n===== {stamp()}  RESULT  from {self.client_address[0]}"
                        f"  path={self.path}  bytes={n} =====\n{text}\n")
        append(ACCESS, f"{stamp()} {self.client_address[0]} POST {self.path} {n}\n")
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, fmt, *args):
        append(ACCESS, f"{stamp()} {self.client_address[0]} " + (fmt % args) + "\n")


if __name__ == "__main__":
    with http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler) as httpd:
        print(f"serving {HERE} on 0.0.0.0:{PORT}")
        print(f"PS4 browser -> http://<host-ip>:{PORT}/")
        print(f"log -> {RESULTS}")
        httpd.serve_forever()
