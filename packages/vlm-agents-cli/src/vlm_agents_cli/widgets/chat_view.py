"""Streaming chat display."""
from __future__ import annotations
import time
from textual.containers import Vertical
from textual.widgets import RichLog, Static


class ChatView(Vertical):
    def __init__(self) -> None:
        super().__init__(id="chat-view")
        self._pending = ""
        self._first_chunk = True
        self._last_update = 0.0

    def compose(self):
        yield RichLog(id="chat-history", highlight=True, markup=True)
        yield Static(id="chat-live", markup=False)

    def _log(self) -> RichLog:
        return self.query_one("#chat-history", RichLog)

    def _live(self) -> Static:
        return self.query_one("#chat-live", Static)

    def append_user(self, text: str) -> None:
        self._log().write(f"[bold cyan]› {text}[/bold cyan]")

    def append_assistant(self, text: str) -> None:
        self._log().write(f"[bold green]‹[/bold green] {text}")

    def append_system(self, text: str) -> None:
        self._log().write(f"[dim]{text}[/dim]")

    def stream_chunk(self, text: str) -> None:
        """Stream deltas to live view with first-chunk immediate and batched updates."""
        self._pending += text
        now = time.monotonic()
        # First chunk immediate
        if self._first_chunk:
            self._first_chunk = False
            self._update_live()
            self._last_update = now
            return
        # Subsequent chunks batched 30-50ms
        if now - self._last_update >= 0.03:
            self._update_live()
            self._last_update = now

    def _update_live(self) -> None:
        live = self._live()
        # Plain text, no markup
        live.update(self._pending)

    def flush(self) -> None:
        if self._pending:
            # Commit pending to history
            self._log().write(f"[bold green]‹[/bold green] {self._pending}")
            self._live().update("")
            self._pending = ""
            self._first_chunk = True