"""Approval dialog for model-requested local shell execution."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Static


class ShellPermissionDialog(ModalScreen):
    BINDINGS = [Binding("escape", "deny", "거부")]
    AUTO_FOCUS = "#deny"

    def __init__(self, command: str, cwd: str, mode: str = "전경") -> None:
        super().__init__()
        self.command = command
        self.cwd = cwd
        self.mode = mode

    def compose(self) -> ComposeResult:
        with Vertical(id="shell-perm-box"):
            yield Static("로컬 명령 실행 요청", markup=False)
            yield Static(f"실행 위치: 이 컴퓨터 · {self.cwd}", markup=False)
            yield Static(f"방식: {self.mode}", markup=False)
            with VerticalScroll(id="shell-perm-cmd"):
                yield Static(self.command, markup=False)
            yield Static("결과는 실행 후 모델에 공유할 내용을 확인합니다.", markup=False)
            yield Button("이번 한 번 허용", id="allow", variant="primary")
            yield Button("거부", id="deny")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(True if event.button.id == "allow" else False)

    def action_deny(self) -> None:
        self.dismiss(False)