"""Camera manager skeleton for W2."""
import asyncio
from pathlib import Path
from .camera import build_ffmpeg_args, classify_source

class CameraManager:
    def __init__(self, source):
        self.source = source
        self.proc = None
        self.frame_queue = asyncio.Queue(maxsize=1)
        self.dropped = 0
        self._stop_event = asyncio.Event()
        self._reconnect_attempts = 0
        self._run_task = None
        self._reader_task = None
        self._first_frame_received = False

    FILTER = "fps=2,scale=448:336:force_original_aspect_ratio=decrease,pad=448:336:(ow-iw)/2:(oh-ih)/2"

    def _classify_source(self):
        return classify_source(self.source)

    def _build_args(self):
        return build_ffmpeg_args(self.source)

    async def start(self):
        self._stop_event.clear()
        if self._run_task is None or self._run_task.done():
            self._run_task = asyncio.create_task(self._run_loop())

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
            self._first_frame_received = False
            # start reader
            self._reader_task = asyncio.create_task(self._reader())
            # wait for proc to finish
            try:
                await self.proc.wait()
            except ProcessLookupError:
                pass
            # cleanup reader
            if self._reader_task:
                self._reader_task.cancel()
                try:
                    await self._reader_task
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass
                self._reader_task = None
            if self._stop_event.is_set():
                break
            kind = self._classify_source()
            if kind == "file":
                # file EOF, do not reconnect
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
                # EOF
                break
            except asyncio.CancelledError:
                break
            except ProcessLookupError:
                break
            except Exception:
                # unexpected read error, stop reader
                break
            # first successful frame resets backoff
            if not self._first_frame_received:
                self._first_frame_received = True
                self._reconnect_attempts = 0
            if self.frame_queue.full():
                try:
                    self.frame_queue.get_nowait()
                    self.dropped += 1
                except asyncio.QueueEmpty:
                    pass
            await self.frame_queue.put(data)

    async def stop(self):
        self._stop_event.set()
        # cancel reader task
        if self._reader_task:
            self._reader_task.cancel()
            try:
                await self._reader_task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
            self._reader_task = None
        # kill process
        if self.proc:
            try:
                self.proc.kill()
            except ProcessLookupError:
                pass
            try:
                await self.proc.wait()
            except ProcessLookupError:
                pass
            self.proc = None
        # cancel run loop
        if self._run_task:
            self._run_task.cancel()
            try:
                await self._run_task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass
            self._run_task = None