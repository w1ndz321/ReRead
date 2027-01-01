"""Local-only shelf. Serve explicit runtime assets and completed PDFs, never drafts."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading
from urllib.parse import urlsplit, unquote

from library import LIMIT, require

ASSETS = {"index.html": "text/html; charset=utf-8", "style.css": "text/css", "excerpts.css": "text/css",
          **{name: "text/javascript; charset=utf-8" for name in
             ("app.js", "locale.js", "library-ui.js", "excerpts.js", "pdf-search.js", "vendor/pdfjs/build/pdf.min.mjs",
              "vendor/pdfjs/build/pdf.worker.min.mjs")}}


def server(lib, port):
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, content, mime="application/json; charset=utf-8", status=200):
            if not isinstance(content, bytes):
                content = json.dumps(content, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            self.respond(False)

        def do_POST(self):
            self.respond(True)

        def respond(self, post):
            host = f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host") not in (host, f"localhost:{self.server.server_port}"):
                return self.send({}, status=403)
            route = urlsplit(self.path).path.removeprefix("/") or "index.html"
            try:
                if post:
                    if (self.headers.get("Origin") != "http://" + self.headers["Host"] or
                            self.headers.get("X-ReRead") != "local"):
                        return self.send({}, status=403)
                    length = int(self.headers.get("Content-Length", 0))
                    require(0 < length <= (LIMIT if route == "api/import" else 1024*1024), "文件为空或超出限制。")
                    data = self.rfile.read(length)
                    with lock:
                        if route == "api/settings":
                            lib.configure(json.loads(data))
                            return self.send({"ok": True})
                        if route == "api/import":
                            get = lambda key: unquote(self.headers.get("X-" + key, ""))
                            meta, added = lib.add(data, Path(get("Filename")).name, mode=get("Mode"),
                                                  kind=get("Type"), focus=get("Focus"))
                            return self.send({"id": meta["id"], "added": added})
                elif route == "data.json":
                    return self.send(lib.index())
                elif route == "api/settings":
                    return self.send(lib.settings())
                elif route in ASSETS:
                    asset = lib.root / "web" / route
                    require(asset.resolve().is_relative_to(lib.root / "web"), "无效资源路径。")
                    return self.send(asset.read_bytes(), ASSETS[route])
                elif match := re.fullmatch(r"papers/([a-z0-9-]+)/(paper|zh)\.pdf", route):
                    file = lib.folder(match[1]) / (match[2]+".pdf")
                    if file.is_file() and not file.is_symlink():
                        return self.send(file.read_bytes(), "application/pdf")
                return self.send({}, status=404)
            except (BrokenPipeError, ConnectionResetError):
                return
            except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
                self.send({"error": str(exc)}, status=400)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(lib, port):
    with server(lib, port) as http:
        print(f"ReRead · http://127.0.0.1:{http.server_port}/", flush=True)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
