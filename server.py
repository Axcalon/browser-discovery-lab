"""Loopback fixture server. All writes are bounded synthetic responses, not persistent actions."""
from collections import deque
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
import threading
import time
from urllib.parse import urlsplit

from build import OUT, build


class LabServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address=("127.0.0.1", 0), *, dynamic=True, prefix="/"):
        self.dynamic = dynamic
        self.prefix = prefix
        self.events = deque(maxlen=256)
        self.versions = {"script": 0, "data": 0, "metadata": 0}
        self.version_lock = threading.Lock()
        super().__init__(address, partial(Handler, directory=str(OUT)))

    @property
    def origin(self):
        return f"http://127.0.0.1:{self.server_port}{self.prefix}"

    def version(self, key):
        with self.version_lock:
            self.versions[key] = min(2, self.versions[key] + 1)
            return self.versions[key]


class Handler(SimpleHTTPRequestHandler):
    def reply(self, body=b"", *, status=200, kind="application/json", headers=None):
        if isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.server.prefix != '/':
            if not self.path.startswith(self.server.prefix):
                return self.reply('{"error":"outside fixture mount"}', status=404)
            self.path = '/' + self.path[len(self.server.prefix):]
        path = urlsplit(self.path).path
        self.server.events.append(("GET", self.path))
        if not self.server.dynamic:
            return super().do_GET()
        if path == "/capabilities.json":
            return self.reply('{"dynamic_server":true,"environment":"loopback"}')
        if path == "/sitemap.xml":
            catalog = json.loads((OUT / "catalog.json").read_text())
            body = "<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>" + "".join(
                f"<url><loc>{self.server.origin}{case['path']}</loc></url>" for case in catalog["cases"]) + "</urlset>"
            return self.reply(body, kind="application/xml")
        if path == "/dynamic/redirect":
            return self.reply(status=302, headers={"Location": "/targets/redirect/1/"})
        if path == "/dynamic/no-content":
            return self.reply(status=204)
        if path == "/dynamic/rate-limit":
            return self.reply('{"fixture":"rate-limited"}', status=429, headers={"Retry-After": "1"})
        if path == "/dynamic/forbidden":
            return self.reply("Owned fixture: access denied", status=403, kind="text/plain")
        if path == "/dynamic/data":
            n = self.server.version("data")
            return self.reply(json.dumps({"links": [f"targets/changing-data/{n}/"], "version": n}))
        if path == "/dynamic/bundle.js":
            n = self.server.version("script")
            return self.reply(f"fetch('/dynamic/echo',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{version:{n}}})}}).catch(()=>{{}});"
                              f"const dormantDestination='/targets/changing-script/{n}/';", kind="application/javascript")
        if path == "/dynamic/metadata.js":
            n = self.server.version("metadata")
            return self.reply("/* identical body, changing metadata */", kind="application/javascript",
                              headers={"Link": '</api/openapi.json>; rel="service-desc"'} if n == 2 else {})
        if path == "/dynamic/parser-script":
            return self.reply("<!doctype html><p>Loading application</p><script src='/dynamic/slow.js'></script>", kind="text/html")
        if path == "/dynamic/slow.js":
            time.sleep(2)
            return self.reply("document.body.insertAdjacentHTML('beforeend','<a href=/targets/parser-script/1/>Ready destination</a>')", kind="application/javascript")
        if path == "/dynamic/stream-document":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"<!doctype html><html><head><title>Streamed document</title></head>")
            self.wfile.flush()
            time.sleep(2)
            self.wfile.write(b"<body><a href='/targets/stream-document/1/'>Delayed body destination</a></body></html>")
            return
        return super().do_GET()

    def do_POST(self):
        path = urlsplit(self.path).path
        self.server.events.append(("POST", path))
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.reply('{"error":"invalid length"}', status=400)
        if length < 0 or length > 16384:
            self.close_connection = True
            return self.reply('{"error":"fixture payload limit"}', status=413)
        body = self.rfile.read(length)
        if not self.server.dynamic or path != "/dynamic/echo":
            return self.reply('{"error":"advertised only"}', status=405)
        try:
            fields = sorted(json.loads(body)) if body else []
        except (ValueError, TypeError):
            fields = ["form"]
        return self.reply(json.dumps({"ok": True, "id": 7, "field_names": fields[:32], "received_bytes": len(body)}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--static", action="store_true")
    options = parser.parse_args()
    build()
    with LabServer(("127.0.0.1", options.port), dynamic=not options.static) as server:
        print(f"Browser Discovery Lab: {server.origin} ({'static' if options.static else 'dynamic'})", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
