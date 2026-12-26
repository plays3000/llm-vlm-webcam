"""Multi-line composer: Enter submits, Shift+Enter inserts a newline."""
from __future__ import annotations

from textual.binding import Binding
from textual.message import Message
from textual.widgets import TextArea


class ComposerSubmitted(Message):
    def __init__(self, text: str, *, shell: bool = False) -> None:
        super().__init__()
        self.text = text
        self.shell = shell


class Composer(TextArea):
    BINDINGS = [
        Binding("enter", "submit", "전송", show=False),
        Binding("shift+enter", "insert_newline", "줄바꿈", show=False),
    ]

    def __init__(self) -> None:
        super().__init__(id="input", placeholder="질문 입력 (Enter 전송 · Shift+Enter 줄바꿈 · / 명령)")
        self.shell_mode = False

    def on_key(self, event) -> None:
        if event.key in ("!", "shift+1", "exclamation_mark") and not self.shell_mode and not self.text.strip():
            event.stop()
            event.prevent_default()
            self.shell_mode = True
            self.placeholder = "셸 모드 — 명령 입력 (Enter 실행 · Esc 일반 모드)"
            return
        if self.shell_mode and event.key in ("escape", "ctrl+c") and not self.text.strip():
            event.stop()
            event.prevent_default()
            self.shell_mode = False
            self.placeholder = "질문 입력 (Enter 전송 · Shift+Enter 줄바꿈 · / 명령)"
            return
        if self.shell_mode and event.key == "backspace" and self.cursor_location == (0, 0):
            event.stop()
            event.prevent_default()
            self.shell_mode = False
            self.placeholder = "질문 입력 (Enter 전송 · Shift+Enter 줄바꿈 · / 명령)"
            return
        # TextArea binds Enter to insert_newline by default; intercept plain Enter.
        if event.key == "enter":
            event.stop()
            event.prevent_default()
            self.action_submit()

    def action_submit(self) -> None:
        text = self.text.strip()
        if text:
            self.clear()
            was_shell = self.shell_mode
            self.clear()
            self.post_message(ComposerSubmitted(text, shell=was_shell))
            self.shell_mode = False
            self.placeholder = "질문 입력 (Enter 전송 · Shift+Enter 줄바꿈 · / 명령)"