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

    FILTER = "fps=2,scale=448:336:force_original_aspect_ratio=decrease,pad=448:336:(ow-iw)/2:(oh-ih)/2"

    def _classify_source(self):
        src = self.source
        if src.startswith(("rtsp://","rtsps://")):
            return "rtsp"
        if src.startswith("/dev/video"):
            return "device"
        if src == "test":
            return "test"
        if src:
            return "file"
        return "unknown"

    def _build_args(self):
        kind = self._classify_source()
        if kind == "test":
            return [
                "ffmpeg","-y","-f","lavfi","-i","testsrc=duration=5:size=448x336:rate=2",
                "-f","rawvideo","-pix_fmt","rgb24","pipe:1"
            ]
        if kind == "rtsp":
            args = ["ffmpeg","-nostdin","-loglevel","error","-rtsp_transport","tcp","-i",self.source,"-an","-vf",self.FILTER,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
        elif kind == "device":
            args = ["ffmpeg","-nostdin","-loglevel","error","-f","v4l2","-i",self.source,"-an","-vf",self.FILTER,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
        elif kind == "file":
            args = ["ffmpeg","-nostdin","-loglevel","error","-re","-i",self.source,"-an","-vf",self.FILTER,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"]
        else:
            raise ValueError(f"지원하지 않는 카메라 소스: {self.source}")
        return args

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