from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import ListItem, ListView, Static


class ModelDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def __init__(self, models: list[str], current: str = "") -> None:
        super().__init__()
        self.models = models
        self.current = current

    def compose(self) -> ComposeResult:
        yield ListView(
            *[ListItem(Static(f"{'● ' if m == self.current else '  '}{m}"), id=f"model-{i}")
              for i, m in enumerate(self.models)],
            id="model-list")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = self.query_one("#model-list", ListView).index
        self.dismiss(self.models[index] if index is not None else None)

    def action_dismiss(self) -> None:
        self.dismiss(None)