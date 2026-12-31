"""HTTP transport for ApiHandlers and new aiohttp server."""
from __future__ import annotations

import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .handlers import ApiHandlers
from aiohttp import web

def make_handler(handlers: ApiHandlers):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:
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
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, json.JSONDecodeError):
                self._send(400, {"error": "invalid JSON"})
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


class HttpServer:
    def __init__(self, host="127.0.0.1", port=8767, runtime=None):
        self.host = host
        self.port = port
        self.runtime = runtime
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None
        self.app: web.Application | None = None
        self._events: list[dict] = []
        # ensure watch has rule attribute for sharing
        if runtime and hasattr(runtime, 'watch'):
            if not hasattr(runtime.watch, 'rule'):
                runtime.watch.rule = None

    async def _create_app(self) -> web.Application:
        app = web.Application()
        app.router.add_get('/health', self.handle_health)
        app.router.add_get('/api/status', self.handle_status)
        app.router.add_get('/api/watch/rule', self.handle_get_rule)
        app.router.add_put('/api/watch/rule', self.handle_put_rule)
        app.router.add_post('/api/watch/start', self.handle_start)
        app.router.add_post('/api/watch/stop', self.handle_stop)
        app.router.add_get('/api/events', self.handle_events)
        app.router.add_get('/api/stream', self.handle_stream)
        app.router.add_get('/api/camera/preview', self.handle_preview)
        return app

    async def handle_health(self, request):
        return web.json_response({"status": "ok"})
    
    async def handle_status(self, request):
        if self.runtime:
            status = self.runtime.get_status()
        else:
            status = {"status": "ok", "server": "vlm-agents"}
        return web.json_response(status)

    async def handle_get_rule(self, request):
        if self.runtime and hasattr(self.runtime, 'watch'):
            rev = self.runtime.watch.revision
            rule = getattr(self.runtime.watch, 'rule', None)
            return web.json_response({"revision": rev, "rule": rule})
        return web.json_response({"revision": 0, "rule": None})

    async def handle_put_rule(self, request):
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"error": "invalid json"}, status=400)
        if self.runtime and hasattr(self.runtime, 'watch'):
            rule = data.get("rule")
            expected = data.get("expected_revision")
            try:
                new_rev = await self.runtime.watch.update_rule(rule, expected_revision=expected if expected is not None else self.runtime.watch.revision)
                self.runtime.watch.rule = rule
                self._events.append({"type": "rule_updated", "revision": new_rev, "rule": rule})
                return web.json_response({"revision": new_rev, "rule": rule})
            except Exception as e:
                return web.json_response({"error": str(e)}, status=409)
        return web.json_response({"revision": 1, "rule": data.get("rule")})

    async def handle_start(self, request):
        if self.runtime:
            res = await self.runtime.start_watch()
            self._events.append({"type": "watch_started", "run_id": res.get("run_id"), "status": res.get("status")})
            return web.json_response(res, status=202)
        return web.json_response({"run_id": "test-run", "status": "started"}, status=202)

    async def handle_stop(self, request):
        if self.runtime:
            res = await self.runtime.stop_watch()
            self._events.append({"type": "watch_stopped", "status": res.get("status")})
            return web.json_response(res)
        return web.json_response({"status": "stopped"})

    async def handle_events(self, request):
        # Optionally filter by after_id param
        after = request.query.get('after_id')
        if self.runtime:
            events = self.runtime.get_events(limit=100)
        else:
            events = self._events
        return web.json_response(events)

    async def handle_stream(self, request):
        resp = web.StreamResponse(status=200, headers={
            'Content-Type': 'text/event-stream',
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
        })
        await resp.prepare(request)
        try:
            while True:
                if request.transport.is_closing():
                    break
                status = self.runtime.get_status() if self.runtime else {"status": "ok"}
                payload = json.dumps(status)
                await resp.write(f"data: {payload}\n\n".encode())
                # also push recent events
                if self._events:
                    ev_payload = json.dumps(self._events[-1])
                    await resp.write(f"event: runtime_event\ndata: {ev_payload}\n\n".encode())
                await asyncio.sleep(1)
        except asyncio.CancelledError:
            pass
        except Exception:
            pass
        return resp

    async def handle_preview(self, request):
        resp = web.StreamResponse(status=200, headers={
            'Content-Type': 'multipart/x-mixed-replace; boundary=frame',
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
        })
        await resp.prepare(request)
        camera = self.runtime.camera if self.runtime else None
        if not camera:
            await resp.write(b'--frame\r\nContent-Type: text/plain\r\n\r\nNo camera\r\n')
            await resp.write_eof()
            return resp
        try:
            from PIL import Image
            import io
            while True:
                if request.transport.is_closing():
                    break
                try:
                    frame = await asyncio.wait_for(camera.frame_queue.get(), timeout=5)
                except asyncio.TimeoutError:
                    # keep connection alive
                    continue
                try:
                    img = Image.frombytes('RGB', (448, 336), frame)
                    buf = io.BytesIO()
                    img.save(buf, format='JPEG')
                    jpeg = buf.getvalue()
                    await resp.write(b'--frame\r\n')
                    await resp.write(b'Content-Type: image/jpeg\r\n')
                    await resp.write(f'Content-Length: {len(jpeg)}\r\n\r\n'.encode())
                    await resp.write(jpeg)
                    await resp.write(b'\r\n')
                except Exception:
                    continue
        except asyncio.CancelledError:
            pass
        except Exception:
            pass
        return resp

    async def start(self):
        self.app = await self._create_app()
        self.runner = web.AppRunner(self.app)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, self.host, self.port)
        await self.site.start()

    async def stop(self):
        if self.site:
            await self.site.stop()
        if self.runner:
            await self.runner.cleanup()