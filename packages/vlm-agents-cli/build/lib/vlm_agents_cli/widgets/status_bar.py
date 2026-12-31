"""Persistent status line (Hermes/Codex pattern): state, elapsed, hints."""
from __future__ import annotations

import time

from textual.widgets import Static

_SPINNER = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


class StatusBar(Static):
    def __init__(self) -> None:
        super().__init__(id="status-bar")
        self._busy = False
        self._started: float | None = None
        self._tick = 0

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        if busy and self._started is None:
            self._started = time.monotonic()
        if not busy:
            self._started = None

    def render_text(self, *, model: str, watch_state: str, event_count: int,
                    reasoning_effort: str = "low") -> str:
        elapsed = f" ⏱ {int(time.monotonic() - self._started)}s" if self._started else ""
        spinner = _SPINNER[self._tick % len(_SPINNER)] if self._busy else "●"
        return (f"{spinner} {model or '(모델 미선택)'} · 생각 {reasoning_effort} · 감시 {watch_state}"
                f" · 이벤트 {event_count}{elapsed}"
                "  ·  Ctrl+O 팔레트 · Ctrl+B 사이드바 · F1 도움말")

    def advance(self, *, model: str, watch_state: str, event_count: int,
                reasoning_effort: str = "low") -> None:
        self._tick += 1
        self.update(self.render_text(model=model, watch_state=watch_state,
                                     event_count=event_count,
                                     reasoning_effort=reasoning_effort))