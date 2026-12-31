"""Agent Runtime for CLI server."""
from __future__ import annotations
import asyncio
from .camera_manager import CameraManager
from .watch_engine import WatchEngine

class AgentRuntime:
    def __init__(self, camera_source="test"):
        self.status = "idle"
        self.camera = CameraManager(camera_source)
        self.watch = WatchEngine()
        self._camera_task = None
        self._watch_task = None
        self.events = []

    async def start(self): 
        self.status = "running"
        self._camera_task = asyncio.create_task(self.camera.start())

    async def shutdown(self):
        self.status = "stopped"
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except asyncio.CancelledError:
                pass
        try:
            await self.camera.stop()
        except Exception:
            pass
        await self.watch.stop()

    async def connect_model(self): 
        # placeholder for model connection
        return {"connected": True}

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

    async def _watch_loop(self):
        try:
            while self.watch.state == "watching":
                try:
                    frame = await asyncio.wait_for(self.camera.frame_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                # dummy processing: just count frames
                self.camera.dropped = max(0, self.camera.dropped)
                # simulate analysis
                await asyncio.sleep(0.01)
        except asyncio.CancelledError:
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
            "revision": self.watch.revision
        }

    def get_events(self, limit=50, *, after_id=None):
        return self.events[-limit:] if self.events else []