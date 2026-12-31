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

    async def start(self): 
        self.status = "running"
        self._camera_task = asyncio.create_task(self.camera.start())

    async def shutdown(self):
        self.status = "stopped"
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
        run_id = await self.watch.start(rule)
        return {"run_id": run_id, "status": self.watch.state}

    async def stop_watch(self):
        await self.watch.stop()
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
        return []