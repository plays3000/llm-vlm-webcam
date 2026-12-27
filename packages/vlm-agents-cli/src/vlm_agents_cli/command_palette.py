"""Ctrl+P command palette (OpenCode command-palette analogue)."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Input, ListItem, ListView, Static

from .commands import matching_commands

COMMANDS = [(c.usage, c.summary) for c in matching_commands("")]


class CommandPalette(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def compose(self) -> ComposeResult:
        yield Input(id="palette-input", placeholder="명령 검색…")
        yield ListView(*[ListItem(Static(f"{cmd}  ·  {desc}"), id=f"cmd-{i}")
                         for i, (cmd, desc) in enumerate(COMMANDS)], id="palette-list")

    async def on_input_changed(self, event: Input.Changed) -> None:
        view = self.query_one("#palette-list", ListView)
        await view.clear()
        for i, spec in enumerate(matching_commands(event.value)):
            await view.append(ListItem(Static(f"{spec.usage}  ·  {spec.summary}"), id=f"cmd-{i}"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = self.query_one("#palette-list", ListView).index
        visible = matching_commands(self.query_one("#palette-input", Input).value)
        self.dismiss(visible[index].name if index is not None and index < len(visible) else None)

    def action_dismiss(self) -> None:
        self.dismiss(None)