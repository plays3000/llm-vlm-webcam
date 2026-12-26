"""HTTP transport for ApiHandlers (stdlib ThreadingHTTPServer, no extra deps)."""
from __future__ import annotations

import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .handlers import ApiHandlers


# Includes a 500,000-char base64 JPEG plus envelope; larger bodies are rejected.
MAX_BODY = 600_000


def make_handler(handlers: ApiHandlers):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:  # keep test output clean
            pass

        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/health":
                self._send(200, {"status": "ok"})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path != "/api":
                self._send(404, {"error": "not found"})
                return
            raw_length = self.headers.get("Content-Length")
            try:
                length = int(raw_length) if raw_length is not None else 0
            except ValueError:
                self._send(400, {"error": "invalid Content-Length"})
                return
            if length < 0 or length > MAX_BODY:
                self._send(413, {"error": "body too large"})
                return
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, json.JSONDecodeError):
                self._send(400, {"error": "invalid JSON"})
                return
            if not isinstance(body, dict):
                self._send(400, {"error": "JSON object expected"})
                return
            op = body.get("op")
            if op == "watch":
                status, payload = asyncio.run(handlers.watch(body))
            elif op == "events":
                status, payload = asyncio.run(handlers.events(body))
            elif op == "snapshot":
                status, payload = asyncio.run(handlers.snapshot(body))
            else:
                self._send(404, {"error": "unknown op"})
                return
            self._send(status, payload)

    return Handler


def serve(handlers: ApiHandlers, host: str = "127.0.0.1", port: int = 8767) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), make_handler(handlers))
    return server