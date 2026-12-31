from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Input, Static

from ..commands import render_help


class HelpDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def __init__(self, query: str = "") -> None:
        super().__init__()
        self.search_query = query

    def compose(self) -> ComposeResult:
        with Vertical(id="help-box"):
            yield Input(id="help-search", value=self.search_query, placeholder="명령 검색…")
            with VerticalScroll(id="help-scroll"):
                yield Static(render_help(self.search_query), id="help-text", markup=False)
            yield Static("↑↓ 스크롤  Esc 닫기", markup=False)

    def on_input_changed(self, event: Input.Changed) -> None:
        self.query_one("#help-text", Static).update(render_help(event.value))

    def action_dismiss(self) -> None:
        self.dismiss(None)