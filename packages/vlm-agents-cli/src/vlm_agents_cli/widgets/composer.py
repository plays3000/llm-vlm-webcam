"""Multi-line composer: Enter submits, Shift+Enter inserts a newline."""
from __future__ import annotations

from textual.binding import Binding
from textual.message import Message
from textual.widgets import TextArea


class ComposerSubmitted(Message):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.text = text


class Composer(TextArea):
    BINDINGS = [
        Binding("enter", "submit", "전송", show=False),
        Binding("shift+enter", "insert_newline", "줄바꿈", show=False),
    ]

    def __init__(self) -> None:
        super().__init__(id="input", placeholder="질문 입력 (Enter 전송 · Shift+Enter 줄바꿈 · / 명령)")

    def on_key(self, event) -> None:
        # TextArea binds Enter to insert_newline by default; intercept plain Enter.
        if event.key == "enter":
            event.stop()
            event.prevent_default()
            self.action_submit()

    def action_submit(self) -> None:
        text = self.text.strip()
        if text:
            self.clear()
            self.post_message(ComposerSubmitted(text))