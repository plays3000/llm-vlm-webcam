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
        # For testing, support testsrc
        if self.source == "test":
            args = [
                "ffmpeg","-y","-f","lavfi","-i","testsrc=duration=1:size=448x336:rate=2",
                "-f","rawvideo","-pix_fmt","rgb24","pipe:1"
            ]
        else:
            args = ["ffmpeg","-i",self.source,"-f","rawvideo","-pix_fmt","rgb24","pipe:1"]
        self.proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
        )
        # start reader task
        asyncio.create_task(self._reader())

    async def _reader(self):
        if not self.proc or not self.proc.stdout:
            return
        frame_size = 448*336*3
        while True:
            try:
                data = await self.proc.stdout.readexactly(frame_size)
            except asyncio.IncompleteReadError:
                break
            # drop oldest if queue full
            if self.frame_queue.full():
                try:
                    self.frame_queue.get_nowait()
                    self.dropped += 1
                except asyncio.QueueEmpty:
                    pass
            await self.frame_queue.put(data)
        # cleanup
        self.proc = None

    async def stop(self):
        if self.proc:
            self.proc.kill()
            await self.proc.wait()
            self.proc = None