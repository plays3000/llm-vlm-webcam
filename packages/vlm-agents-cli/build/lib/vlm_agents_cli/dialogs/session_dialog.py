from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import ListItem, ListView, Static


class SessionDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def __init__(self, sessions: list[dict], current: str = "") -> None:
        super().__init__()
        self.sessions = sessions
        self.current = current

    def compose(self) -> ComposeResult:
        yield ListView(
            *[ListItem(Static(f"{'● ' if s['id'] == self.current else '  '}{s['id'][:8]} · {s.get('model', '')}"),
                       id=f"session-{i}") for i, s in enumerate(self.sessions)],
            id="session-list")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = self.query_one("#session-list", ListView).index
        self.dismiss(self.sessions[index]["id"] if index is not None else None)

    def action_dismiss(self) -> None:
        self.dismiss(None)