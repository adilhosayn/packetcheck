"""A small local web server. It only listens on this computer and calls nothing outside it."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .store import Store

WEB = Path(__file__).resolve().parent.parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}
LARGEST_BODY = 10_000


def make_server(port=8000, store=None):
    store = store or Store()

    class Handler(BaseHTTPRequestHandler):
        def send(self, status, body, kind="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            """Refuse requests that reach this server through some other site name."""
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            if host in ("127.0.0.1", "localhost"):
                return True
            self.send(403, {"error": "This demo only answers on this computer."})
            return False

        def do_GET(self):
            if not self.local():
                return
            if self.path == "/api/packets":
                self.send(200, store.all())
            elif self.path in FILES:
                name, kind = FILES[self.path]
                self.send(200, (WEB / name).read_bytes(), kind)
            else:
                self.send(404, {"error": "Not found."})

        def do_POST(self):
            if not self.local():
                return
            if self.path != "/api/review":
                return self.send(404, {"error": "Not found."})
            if self.headers.get_content_type() != "application/json":
                return self.send(415, {"error": "Please send JSON."})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= LARGEST_BODY:
                    return self.send(413, {"error": "That request is empty or too large."})
                data = json.loads(self.rfile.read(size))
                view = store.review(data["packet_id"], data["reviewer"], data["outcome"], data.get("note", ""))
            except (KeyError, TypeError, AttributeError):
                self.send(400, {"error": "The packet or a review detail is missing."})
            except json.JSONDecodeError:
                self.send(400, {"error": "That was not valid JSON."})
            except ValueError as problem:
                self.send(400, {"error": str(problem)})
            else:
                self.send(200, view)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
