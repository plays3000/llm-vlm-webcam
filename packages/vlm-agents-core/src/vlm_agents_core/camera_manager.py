"""Camera manager skeleton for W2."""
import asyncio
from pathlib import Path

class CameraManager:
    def __init__(self, source):
        self.source = source
        self.proc = None
        self.frame_queue = asyncio.Queue(maxsize=1)
        self.dropped = 0

    async def start(self):
        pass

    async def stop(self):
        if self.proc:
            self.proc.kill()
            self.proc = None