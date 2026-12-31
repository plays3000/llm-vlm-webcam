"""Session list sidebar."""
from __future__ import annotations

from textual.widgets import DataTable

from ..state import format_session_rows


class SessionPanel(DataTable):
    def __init__(self) -> None:
        super().__init__(id="session-panel", zebra_stripes=True, cursor_type="row")

    def on_mount(self) -> None:
        self.add_columns("세션", "생성", "모델")

    def refresh_from(self, store, *, current: str | None = None) -> None:
        self.clear()
        for row in format_session_rows(store, current=current):
            self.add_row(*row)