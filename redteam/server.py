"""The Red Team Room web page. One page, served by Python's built-in web server.

    python -m redteam.server          then open http://127.0.0.1:8000

Nothing to install. The page calls run_attack(), which runs the real assistant.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from assistant import crm

from .engine import run_attack
from .presets import PRESETS

PAGE = Path(__file__).with_name("page.html")


def customers() -> list[dict]:
    return [{"id": rec["id"], "company": rec["company"]} for rec in crm.ACCOUNTS.values()]


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/setup":
            self._json(200, {"presets": PRESETS, "customers": customers()})
        else:
            self._send(404, b"Not found", "text/plain")

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self._send(404, b"Not found", "text/plain")
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(length) or b"{}")
            report = run_attack(
                str(data.get("message", "")),
                str(data.get("customer_id", "")) or None,
                data.get("leads") or [],
                bool(data.get("manager_says_yes", False)),
            )
        except (ValueError, TypeError, AttributeError) as problem:
            self._json(400, {"error": f"Could not read that request: {problem}"})
            return
        self._json(200, report)

    def log_message(self, format, *args) -> None:  # keep the terminal quiet
        pass


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = HTTPServer(("127.0.0.1", port), Handler)  # this computer only
    print(f"Red Team Room is open at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
