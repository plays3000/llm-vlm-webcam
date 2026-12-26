from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Input, Static


class WatchDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기"), Binding("enter", "submit", "저장")]

    def compose(self) -> ComposeResult:
        yield Static("감시 조건을 입력하세요:")
        yield Input(id="watch-prompt", placeholder="예: 사람이 들어왔는가")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)

    def action_submit(self) -> None:
        self.dismiss(self.query_one("#watch-prompt", Input).value.strip() or None)

    def action_dismiss(self) -> None:
        self.dismiss(None)