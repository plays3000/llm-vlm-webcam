"""Event ledger sidebar table."""
from __future__ import annotations

from textual.widgets import DataTable

from ..state import format_event_rows


class EventPanel(DataTable):
    def __init__(self) -> None:
        super().__init__(id="event-panel", zebra_stripes=True, cursor_type="row")

    def on_mount(self) -> None:
        self.add_columns("시각", "이벤트", "심각도", "근거")

    def refresh_from(self, ledger, session_id: str) -> None:
        self.clear()
        for row in format_event_rows(ledger, session_id):
            self.add_row(*row)


