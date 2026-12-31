"""Camera manager skeleton for W2."""
import asyncio
from pathlib import Path

class CameraManager:
    def __init__(self, source):
        self.source = source
        self.proc = None
        self.frame_queue = asyncio.Queue(maxsize=1)
        self.dropped = 0
        self._stop_event = asyncio.Event()
        self._reconnect_attempts = 0

    def _build_args(self):
        if self.source == "test":
            return [
                "ffmpeg","-y","-f","lavfi","-i","testsrc=duration=5:size=448x336:rate=2",
                "-f","rawvideo","-pix_fmt","rgb24","pipe:1"
            ]
        return ["ffmpeg","-i",self.source,"-f","rawvideo","-pix_fmt","rgb24","pipe:1"]

    async def start(self):
        self._stop_event.clear()
        asyncio.create_task(self._run_loop())

    async def _run_loop(self):
        while not self._stop_event.is_set():
            args = self._build_args()
            try:
                self.proc = await asyncio.create_subprocess_exec(
                    *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
                )
            except Exception:
                await asyncio.sleep(0.5)
                continue
            self._reconnect_attempts = 0
            # start reader
            reader_task = asyncio.create_task(self._reader())
            # wait for proc to finish
            await self.proc.wait()
            reader_task.cancel()
            try:
                await reader_task
            except asyncio.CancelledError:
                pass
            if self._stop_event.is_set():
                break
            backoff = min(15, 1 * (2 ** self._reconnect_attempts))
            self._reconnect_attempts += 1
            await asyncio.sleep(backoff)

    async def _reader(self):
        if not self.proc or not self.proc.stdout:
            return
        frame_size = 448*336*3
        while not self._stop_event.is_set():
            try:
                data = await self.proc.stdout.readexactly(frame_size)
            except asyncio.IncompleteReadError:
                break
            except asyncio.CancelledError:
                break
            if self.frame_queue.full():
                try:
                    self.frame_queue.get_nowait()
                    self.dropped += 1
                except asyncio.QueueEmpty:
                    pass
            await self.frame_queue.put(data)

    async def stop(self):
        self._stop_event.set()
        if self.proc:
            self.proc.kill()
            await self.proc.wait()
            self.proc = None