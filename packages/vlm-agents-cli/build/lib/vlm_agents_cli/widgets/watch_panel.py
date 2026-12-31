"""Watch rule / state sidebar."""
from __future__ import annotations

from textual.widgets import Static

from ..state import format_watch_panel


class WatchPanel(Static):
    def __init__(self) -> None:
        super().__init__(id="watch-panel")

    def refresh_from(self, *, rule: str, state: str, confirm: int = 2, cooldown_sec: int = 60) -> None:
        self.update(format_watch_panel(rule=rule, state=state, confirm=confirm,
                                       cooldown_sec=cooldown_sec))