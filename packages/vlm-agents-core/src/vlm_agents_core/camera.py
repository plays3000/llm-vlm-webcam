"""Camera source handling: classification, FFmpeg argv, device listing, one-frame test."""
from __future__ import annotations

import asyncio as aio
import os
import shutil
from pathlib import Path

FILTER = ("fps=2,scale=448:336:force_original_aspect_ratio=decrease,"
          "pad=448:336:(ow-iw)/2:(oh-ih)/2")

def classify_source(src: str) -> str:
    if src.startswith(("rtsp://", "rtsps://")):
        return "rtsp"
    if src.startswith("/dev/video"):
        return "device"
    if src == "test":
        return "test"
    if src:
        return "file"
    return "unknown"

def build_ffmpeg_args(src: str) -> list[str]:
    kind = classify_source(src)
    if kind == "test":
        return [
            "ffmpeg","-y","-f","lavfi","-i","testsrc=duration=5:size=448x336:rate=2",
            "-f","rawvideo","-pix_fmt","rgb24","pipe:1"
        ]
    if kind == "rtsp":
        opts = ["-rtsp_transport", "tcp"]
        fmt = []
    elif kind == "device":
        p = Path(src)
        if not p.is_char_device() or not os.access(p, os.R_OK):
            raise ValueError(f"V4L2 장치에 접근할 수 없습니다: {src}")
        opts = []
        fmt = ["-f", "v4l2"]
    elif kind == "file":
        p = Path(src)
        if not p.is_file() or not os.access(p, os.R_OK):
            raise ValueError(f"파일에 접근할 수 없습니다: {src}")
        opts = ["-re"]
        fmt = []
    else:
        raise ValueError(f"지원하지 않는 카메라 소스: {src}")
    return ["ffmpeg", "-nostdin", "-loglevel", "error", *opts, *fmt, "-i", src,
            "-an", "-vf", FILTER, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]

def list_devices() -> list[str]:
    if os.name != "posix" or not Path("/dev").is_dir():
        return []
    return sorted(str(p) for p in Path("/dev").glob("video[0-9]*")
                  if p.is_char_device() and os.access(p, os.R_OK))

async def test_one_frame(src: str, *, timeout: float = 15) -> tuple[int, int]:
    if not shutil.which("ffmpeg"):
        raise ValueError("FFmpeg가 필요합니다.")
    args = build_ffmpeg_args(src)
    # override for single frame
    if classify_source(src) == "test":
        args = [
            "ffmpeg","-y","-f","lavfi","-i","testsrc=duration=5:size=448x336:rate=2",
            "-frames:v","1","-vf",FILTER,"-pix_fmt","rgb24","-f","rawvideo","pipe:1"
        ]
    else:
        args = args[: args.index("-i")] + ["-i", src, "-frames:v", "1",
                "-vf", FILTER, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    proc = await aio.create_subprocess_exec(
        *args, stdout=aio.subprocess.PIPE, stderr=aio.subprocess.DEVNULL)
    try:
        data = await aio.wait_for(proc.stdout.readexactly(448 * 336 * 3), timeout)
    except (aio.IncompleteReadError, aio.TimeoutError) as exc:
        raise ValueError(f"프레임을 디코드할 수 없습니다: {src}") from exc
    finally:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.communicate()
    return 448, 336