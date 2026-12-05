"""hello-factory: the smallest possible solution under Integrator Software Factory.

It exists to prove the whole path end to end: repo -> pipeline -> "Ny version klar" in
Factory -> blue/green deploy on a Docker host -> Entra login -> health checks.
"""

import html
import json
import os
import socket
from datetime import datetime, timezone
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STATIC = Path(__file__).resolve().parent / "static"
TYPES = {".css": "text/css; charset=utf-8", ".woff2": "font/woff2"}
STARTED = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

PAGE = """<!doctype html><html lang="da"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>hello-factory</title>
<link href="/static/style.css" rel="stylesheet">
</head><body><header>Integrator <strong>hello-factory</strong></header><main>
<h1>Hej{name} 👋</h1>
<p class="tagline">Built and run by Integrator Software Factory</p><p>Denne løsning (blå/grøn-testet) kører på en Docker-host, som Integrator Software Factory administrerer.</p>
<dl><dt>Container</dt><dd>{host}</dd><dt>Startet</dt><dd>{started}</dd></dl>
</main><footer><a href="/healthz">Health</a></footer></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/healthz":
            self._send(200, "application/json", json.dumps({"status": "ok"}))
            return
        if self.path.startswith("/static/"):
            self._static(self.path[len("/static/"):].split("?")[0])
            return
        email = self.headers.get("X-Auth-Request-Email", "")
        name = f", {html.escape(email.split('@')[0].split('.')[0].title())}" if email else ""
        self._send(200, "text/html; charset=utf-8",
                   PAGE.format(name=name, host=socket.gethostname(), started=STARTED))

    def _static(self, rel):
        """Serve a file below static/ (CSS and self-hosted fonts); anything else is a 404."""
        path = (STATIC / rel).resolve()
        if STATIC not in path.parents or path.suffix not in TYPES or not path.is_file():
            self._send(404, "text/plain; charset=utf-8", "not found")
            return
        self._send(200, TYPES[path.suffix], path.read_bytes(), cache="public, max-age=86400")

    def _send(self, status, ctype, body, cache=None):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if cache:
            self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        if "/healthz" not in (args[0] if args else ""):
            super().log_message(fmt, *args)


def main():
    ThreadingHTTPServer(("0.0.0.0", int(os.getenv("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()
