"""Agent Runtime for CLI server."""
from __future__ import annotations
import asyncio

class AgentRuntime:
    def __init__(self):
        self.status = "idle"

    async def start(self): 
        self.status = "running"

    async def shutdown(self):
        self.status = "stopped"

    async def connect_model(self): pass
    async def start_camera(self): pass
    async def stop_camera(self): pass
    async def start_watch(self, rule=None, *, expected_revision=None): pass
    async def stop_watch(self): pass
    async def update_rule(self, rule, *, expected_revision): pass

    def get_status(self): return {"status": self.status}
    def get_events(self, limit=50, *, after_id=None): return []