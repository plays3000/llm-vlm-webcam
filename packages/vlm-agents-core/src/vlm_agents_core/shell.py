"""Local shell execution with job tracking (OpenCode shell.ts analogue).

User-initiated commands only. This is not a sandbox: commands run with the
user's account privileges. Output is stored in memory, never in the event DB.
"""
from __future__ import annotations

import asyncio as aio
import codecs
import os
import re
import secrets
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_TIMEOUT_MS = 120_000
MAX_TIMEOUT_MS = 600_000
DEFAULT_LIMIT = 65_536

_SHELL = os.environ.get("SHELL", "/bin/sh")
_SECRET = re.compile(r"(?i)(password|token|api[_-]?key|secret)\s*=\s*\S+")


@dataclass(frozen=True)
class ShellRequest:
    command: str
    workdir: Path
    timeout: int | None = None  # milliseconds
    background: bool = False


@dataclass(frozen=True)
class OutputPage:
    output: str
    cursor: int
    size: int
    truncated: bool


@dataclass
class ShellInfo:
    id: str
    session_id: str
    command: str
    cwd: str
    status: str = "running"
    started_ms: int = 0
    completed_ms: int | None = None
    exit_code: int | None = None
    signal: int | None = None
    background: bool = False
    _proc: Any = field(default=None, repr=False)
    _buffer: bytearray = field(default_factory=bytearray, repr=False)
    _task: Any = field(default=None, repr=False)
    _done: Any = field(default=None, repr=False)


def _sanitize(text: str) -> str:
    text = _SECRET.sub(lambda m: m.group(1) + "=***", text)
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)


class ShellManager:
    def __init__(self) -> None:
        self._jobs: dict[tuple[str, str], ShellInfo] = {}

    async def start(self, session_id: str, request: ShellRequest) -> ShellInfo:
        if not request.command.strip():
            raise ValueError("command must not be empty")
        cwd = Path(request.workdir).resolve()
        if not cwd.is_dir():
            raise ValueError(f"workdir is not a directory: {cwd}")
        info = ShellInfo(
            id="sh_" + secrets.token_hex(8), session_id=session_id,
            command=request.command, cwd=str(cwd), started_ms=int(time.time() * 1000),
            background=request.background)
        info._done = aio.Event()
        self._jobs[(session_id, info.id)] = info
        try:
            info._proc = await aio.create_subprocess_exec(
                _SHELL, "-c", request.command, cwd=str(cwd),
                stdin=aio.subprocess.DEVNULL, stdout=aio.subprocess.PIPE,
                stderr=aio.subprocess.STDOUT, start_new_session=True)
        except (OSError, ValueError) as exc:
            info.status = "error"
            info.completed_ms = int(time.time() * 1000)
            info._done.set()
            raise
        info._task = aio.create_task(self._collect(info, request.timeout))
        if request.background:
            return info
        if request.timeout is not None:
            try:
                await aio.wait_for(info._done.wait(), timeout=max(request.timeout, 1) / 1000)
            except aio.TimeoutError:
                pass
            if info.status == "running":
                await self._terminate(info, "timeout")
        else:
            await info._done.wait()
        return info

    async def _collect(self, info: ShellInfo, timeout: int | None) -> None:
        try:
            decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
            while True:
                chunk = await info._proc.stdout.read(65536)
                if not chunk:
                    break
                info._buffer.extend(chunk)
            if timeout is not None and info.status == "running" and info._proc.returncode is None:
                await aio.wait_for(info._proc.wait(), timeout=max(timeout, 1) / 1000)
            if info.status == "running":
                await info._proc.wait()
            if info.status == "running":
                info.status = "exited"
                info.exit_code = info._proc.returncode
                info.completed_ms = int(time.time() * 1000)
        except aio.TimeoutError:
            pass
        finally:
            if info.status == "running":
                info.status = "exited"
                info.exit_code = info._proc.returncode
                info.completed_ms = int(time.time() * 1000)
            info._done.set()

    async def _terminate(self, info: ShellInfo, status: str) -> ShellInfo:
        if info.status != "running":
            return info
        try:
            os.killpg(os.getpgid(info._proc.pid), 15)
        except (ProcessLookupError, PermissionError, OSError):
            pass
        try:
            await aio.wait_for(info._proc.wait(), timeout=3)
        except aio.TimeoutError:
            try:
                os.killpg(os.getpgid(info._proc.pid), 9)
            except (ProcessLookupError, PermissionError, OSError):
                pass
            await info._proc.wait()
        info.status = status
        info.exit_code = info._proc.returncode
        info.completed_ms = int(time.time() * 1000)
        info._done.set()
        return info

    def _lookup(self, session_id: str, job_id: str) -> ShellInfo:
        try:
            return self._jobs[(session_id, job_id)]
        except KeyError:
            raise KeyError(job_id) from None

    def list_jobs(self, session_id: str) -> list[ShellInfo]:
        return [info for (sid, _), info in self._jobs.items() if sid == session_id]

    async def wait(self, session_id: str, job_id: str) -> ShellInfo:
        info = self._lookup(session_id, job_id)
        await info._done.wait()
        return info

    def output(self, session_id: str, job_id: str, *, cursor: int = 0,
               limit: int = DEFAULT_LIMIT) -> OutputPage:
        info = self._lookup(session_id, job_id)
        raw = bytes(info._buffer)
        chunk = raw[cursor:cursor + limit]
        text = _sanitize(chunk.decode("utf-8", errors="replace"))
        return OutputPage(output=text, cursor=cursor + len(chunk),
                          size=len(raw), truncated=cursor + limit < len(raw))

    async def stop(self, session_id: str, job_id: str) -> ShellInfo:
        info = self._lookup(session_id, job_id)
        return await self._terminate(info, "killed")

    async def aclose(self) -> None:
        for info in list(self._jobs.values()):
            if info.status == "running":
                await self._terminate(info, "killed")
        self._jobs.clear()