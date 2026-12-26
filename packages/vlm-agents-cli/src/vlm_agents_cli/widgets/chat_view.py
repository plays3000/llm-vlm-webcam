"""Streaming chat display."""
from __future__ import annotations

from textual.widgets import RichLog


class ChatView(RichLog):
    def __init__(self) -> None:
        super().__init__(id="chat-view", highlight=True, markup=True)

    def append_user(self, text: str) -> None:
        self.write(f"[bold cyan]› {text}[/bold cyan]")

    def append_assistant(self, text: str) -> None:
        self.write(f"[bold green]‹[/bold green] {text}")

    def append_system(self, text: str) -> None:
        self.write(f"[dim]{text}[/dim]")