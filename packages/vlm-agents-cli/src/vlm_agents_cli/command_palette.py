"""Ctrl+P command palette (OpenCode command-palette analogue)."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Input, ListItem, ListView, Static

from .commands import BY_NAME, matching_commands

COMMANDS = [(c.usage, c.summary) for c in matching_commands("")]


class CommandPalette(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def compose(self) -> ComposeResult:
        yield Input(id="palette-input", placeholder="명령 검색…")
        yield ListView(id="palette-list")

    async def on_mount(self) -> None:
        view = self.query_one("#palette-list", ListView)
        for i, spec in enumerate(matching_commands("")):
            item = ListItem(Static(f"{spec.usage}  ·  {spec.summary}"), id=f"cmd-{i}")
            item._spec = spec
            await view.append(item)

    async def on_input_changed(self, event: Input.Changed) -> None:
        view = self.query_one("#palette-list", ListView)
        filtered = matching_commands(event.value)
        # Remove excess items first (from end) to reuse IDs
        while len(view.children) > len(filtered):
            await view.pop()
        # Update existing items and append new ones for growth
        for i, spec in enumerate(filtered):
            if i < len(view.children):
                item = view.children[i]
                static = item.query_one(Static)
                static.update(f"{spec.usage}  ·  {spec.summary}")
                item._spec = spec
            else:
                item = ListItem(Static(f"{spec.usage}  ·  {spec.summary}"), id=f"cmd-{i}")
                item._spec = spec
                await view.append(item)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        query = event.value.strip()
        if not query:
            self.dismiss(None)
            return
        # Exact command name / alias match
        spec = BY_NAME.get(query)
        if spec:
            self.dismiss(spec.name)
            return
        # Try matching without leading slash for convenience
        spec = BY_NAME.get(query if query.startswith("/") else "/" + query)
        if spec:
            self.dismiss(spec.name)
            return
        # Fallback to first fuzzy match – return name only, no free text
        matches = matching_commands(query)
        if matches:
            # If only one match, accept it
            if len(matches) == 1:
                self.dismiss(matches[0].name)
                return
            # Multiple matches: do not submit free text, keep palette open
            self.dismiss(None)
            return
        # No match → keep palette open
        self.dismiss(None)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        view = self.query_one("#palette-list", ListView)
        index = view.index
        if index is not None and index < len(view.children):
            item = view.children[index]
            spec = getattr(item, "_spec", None)
            self.dismiss(spec.name if spec else None)
        else:
            self.dismiss(None)

    def action_dismiss(self) -> None:
        self.dismiss(None)