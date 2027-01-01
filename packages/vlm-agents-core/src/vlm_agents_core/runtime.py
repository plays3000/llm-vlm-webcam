"""Agent Runtime for CLI server."""
from __future__ import annotations
import asyncio
import time
import base64
import secrets
from .camera_manager import CameraManager
from .watch_engine import WatchEngine
from .lamp_watch import LampWatcher
from .memory import EventLedger
from vlm_agents_schema import WatchRule

class AgentRuntime:
    def __init__(self, camera_source="test"):
        self.status = "idle"
        self.camera = CameraManager(camera_source)
        self.watch = WatchEngine()
        self._camera_task = None
        self._watch_task = None
        self._frame_task = None
        self.events = []
        self._frame_seq = 0
        self._latest_jpeg = None
        self._frame_cond = asyncio.Condition()
        self._latest_raw = None
        self._watcher = None
        self._ledger = None
        self._last_check = 0.0
        self._model_connected = False
        self._provider = None

    async def start(self): 
        self.status = "running"
        self._camera_task = asyncio.create_task(self.camera.start())
        self._frame_task = asyncio.create_task(self._frame_consumer())

    async def shutdown(self):
        self.status = "stopped"
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except asyncio.CancelledError:
                pass
        if self._frame_task:
            self._frame_task.cancel()
            try:
                await self._frame_task
            except asyncio.CancelledError:
                pass
        try:
            await self.camera.stop()
        except Exception:
            pass
        await self.watch.stop()

    async def connect_model(self): 
        # Simulate real model connection tracking
        self._model_connected = True
        return {"connected": self._model_connected}

    async def start_camera(self): 
        await self.camera.start()

    async def stop_camera(self): 
        await self.camera.stop()

    async def start_watch(self, rule=None, *, expected_revision=None):
        if self.status != "running":
            raise RuntimeError("Runtime not running")
        run_id = await self.watch.start(rule)
        self.events.append({"type":"watch_started","run_id":run_id,"revision":self.watch.revision})
        # start frame consumer
        if self._watch_task is None or self._watch_task.done():
            self._watch_task = asyncio.create_task(self._watch_loop())
        return {"run_id": run_id, "status": self.watch.state}

    async def _frame_consumer(self):
        try:
            from PIL import Image
            import io
            while self.status == "running":
                try:
                    frame = await asyncio.wait_for(self.camera.frame_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                # build jpeg
                try:
                    img = Image.frombytes('RGB', (448, 336), frame)
                    buf = io.BytesIO()
                    img.save(buf, format='JPEG', quality=70)
                    jpeg = buf.getvalue()
                except Exception:
                    jpeg = None
                async with self._frame_cond:
                    self._frame_seq += 1
                    self._latest_raw = frame
                    self._latest_jpeg = jpeg
                    self._frame_cond.notify_all()
        except asyncio.CancelledError:
            pass

    async def _watch_loop(self):
        try:
            # Stub provider for tests / minimal integration
            class _StubProvider:
                async def lamp_frame(self, req):
                    return None
                async def lamp_ask(self, req):
                    class _Resp:
                        answer = '{"state":"no","summary":"stub"}'
                    return _Resp()
                async def lamp_end(self, session):
                    return None

            watcher = None
            ledger = None
            last_check = 0.0
            last_revision = None
            # Use existing condition for frame notifications
            while self.watch.state == "watching":
                # Wait for a new frame or state change
                async with self._frame_cond:
                    # Timeout to allow state re-check
                    try:
                        await asyncio.wait_for(
                            self._frame_cond.wait_for(
                                lambda: self._latest_raw is not None or self.watch.state != "watching"
                            ),
                            timeout=0.5,
                        )
                    except asyncio.TimeoutError:
                        continue
                    if self.watch.state != "watching":
                        break
                    if self._latest_raw is None:
                        continue
                rule = self.watch.rule
                if rule is None:
                    # No rule configured, wait for next frame
                    await asyncio.sleep(0.05)
                    continue
                # Normalize rule to WatchRule
                if not isinstance(rule, WatchRule):
                    try:
                        rule = WatchRule(**rule) if isinstance(rule, dict) else WatchRule(prompt=str(rule))
                    except Exception:
                        await asyncio.sleep(0.05)
                        continue
                # Detect revision change and recreate watcher
                current_rev = self.watch.revision
                if watcher is None or last_revision != current_rev:
                    # Cleanup previous watcher
                    if watcher is not None:
                        try:
                            await watcher.stop()
                        except Exception:
                            pass
                    if ledger is None:
                        ledger = EventLedger("/tmp/vlm_runtime_ledger.db")
                    provider = self._provider or _StubProvider()
                    try:
                        watcher = LampWatcher(provider, ledger, rule, owner_session_id=secrets.token_hex(16))
                    except Exception:
                        # If initialization fails, skip processing
                        await asyncio.sleep(0.05)
                        continue
                    last_revision = current_rev
                # Push latest frame if available
                jpeg_bytes = self._latest_jpeg
                if jpeg_bytes:
                    try:
                        jpeg_b64 = base64.b64encode(jpeg_bytes).decode("ascii")
                        await watcher.push_frame(jpeg_b64)
                    except Exception:
                        pass
                # Check interval based on rule
                now = time.monotonic()
                interval = getattr(rule, "interval_sec", 5)
                if now - last_check >= interval:
                    last_check = now
                    try:
                        # LampWatcher.check internally processes verdict via process_verdict and stores to ledger
                        await watcher.check(monotonic_now=now)
                    except Exception:
                        pass
                else:
                    # Avoid busy loop
                    await asyncio.sleep(0.05)
        except asyncio.CancelledError:
            # Cleanup watcher on cancellation
            try:
                if watcher is not None:
                    await watcher.stop()
            except Exception:
                pass
            raise
        except Exception:
            # Swallow unexpected errors to keep runtime stable
            pass

    async def stop_watch(self):
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except asyncio.CancelledError:
                pass
            self._watch_task = None
        await self.watch.stop()
        self.events.append({"type":"watch_stopped","run_id":None})
        return {"status": self.watch.state}

    async def update_rule(self, rule, *, expected_revision):
        new_rev = await self.watch.update_rule(rule, expected_revision)
        return {"revision": new_rev}

    def get_status(self):
        return {
            "status": self.status,
            "camera_queue": self.camera.frame_queue.qsize(),
            "watch_state": self.watch.state,
            "run_id": self.watch.run_id,
            "revision": self.watch.revision,
            "frame_seq": self._frame_seq
        }

    async def wait_frame(self, last_seq):
        async with self._frame_cond:
            await self._frame_cond.wait_for(lambda: self._frame_seq > last_seq)
            return self._frame_seq, self._latest_jpeg

    def get_events(self, limit=50, *, after_id=None):
        return self.events[-limit:] if self.events else []