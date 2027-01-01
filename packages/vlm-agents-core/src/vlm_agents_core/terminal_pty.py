"""POSIX PTY handoff for /terminal (separate from pipe-based shell jobs)."""
from __future__ import annotations

import asyncio as aio
import os
import sys
import pty
import shutil
import signal
import subprocess
import termios
import tty


class TerminalPty:
    def __init__(self, cwd: str | None = None) -> None:
        self.cwd = cwd or os.getcwd()
        self._proc: subprocess.Popen | None = None
        self._master: int | None = None
        self._saved_attrs = None
        self._old_winch = None

    async def open(self, cols: int, rows: int) -> None:
        if os.name != "posix":
            raise RuntimeError("PTY는 POSIX 전용입니다.")
        shell = os.environ.get("SHELL", "/bin/sh")
        master, slave = pty.openpty()
        import fcntl, struct
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        try:
            self._saved_attrs = termios.tcgetattr(sys.stdin.fileno())
        except Exception:  # noqa: BLE001 - non-TTY stdin in tests
            self._saved_attrs = None
        self._proc = subprocess.Popen([shell], cwd=self.cwd, stdin=slave,
                                      stdout=slave, stderr=slave, close_fds=True)
        os.close(slave)
        self._master = master
        try:
            tty.setraw(sys.stdin.fileno())
        except Exception:  # noqa: BLE001
            pass
        self._old_winch = signal.getsignal(signal.SIGWINCH)
        signal.signal(signal.SIGWINCH, self._on_winch)

    def _on_winch(self, *_args) -> None:
        try:
            import shutil
            size = shutil.get_terminal_size()
            import fcntl, struct, termios
            fcntl.ioctl(self._master, termios.TIOCSWINSZ,
                        struct.pack("HHHH", size.lines, size.columns, 0, 0))
        except Exception:  # noqa: BLE001
            pass

    def write(self, data: bytes) -> None:
        if self._master is not None:
            os.write(self._master, data)

    async def wait(self) -> int:
        if self._proc is None:
            return 0
        while self._proc.poll() is None:
            try:
                chunk = os.read(self._master, 65536)
                if chunk:
                    os.write(sys.stdout.fileno(), chunk)
            except OSError:
                break
            await aio.sleep(0.01)
        return self._proc.wait()

    async def close(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
            try:
                import time
                deadline = time.time() + 3
                while self._proc.poll() is None and time.time() < deadline:
                    await aio.sleep(0.01)
            except Exception:  # noqa: BLE001
                pass
            if self._proc.poll() is None:
                self._proc.kill()
        if self._master is not None:
            os.close(self._master)
            self._master = None
        if self._old_winch is not None:
            signal.signal(signal.SIGWINCH, self._old_winch)
        if self._saved_attrs is not None:
            try:
                termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self._saved_attrs)
            except (OSError, AttributeError, ValueError):
                pass


import sys  # noqa: E402 - used by TerminalPty methods