"""Ctrl+P command palette (OpenCode command-palette analogue)."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Input, ListItem, ListView, Static

COMMANDS = [
    ("/connect http://127.0.0.1:8000/v1", "서버 연결"),
    ("/models", "모델 목록"),
    ("/model", "모델 선택 (다이얼로그)"),
    ("/rule", "감시 조건 설정 (다이얼로그)"),
    ("/detect", "감지할 이벤트 입력 후 감시 시작 (다이얼로그)"),
    ("/watch", "감시 시작"),
    ("/stop", "감시 중지"),
    ("/events", "최근 알림"),
    ("/sessions", "세션 목록 (다이얼로그)"),
    ("/mcp", "MCP 도구 상태"),
    ("/help", "도움말"),
    ("/clear", "채팅 기록 초기화"),
    ("/quit", "종료"),
]


class CommandPalette(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def compose(self) -> ComposeResult:
        yield Input(id="palette-input", placeholder="명령 검색…")
        yield ListView(*[ListItem(Static(f"{cmd}  ·  {desc}"), id=f"cmd-{i}")
                         for i, (cmd, desc) in enumerate(COMMANDS)], id="palette-list")

    def on_input_changed(self, event: Input.Changed) -> None:
        query = event.value.strip().lower()
        view = self.query_one("#palette-list", ListView)
        view.clear()
        for i, (cmd, desc) in enumerate(COMMANDS):
            if not query or query in cmd.lower() or query in desc.lower():
                view.append(ListItem(Static(f"{cmd}  ·  {desc}"), id=f"cmd-{i}"))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self.dismiss(event.value.strip() or None)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = self.query_one("#palette-list", ListView).index
        visible = [c for c in COMMANDS
                   if not self.query_one("#palette-input", Input).value.strip()
                   or self.query_one("#palette-input", Input).value.strip().lower() in c[0].lower()
                   or self.query_one("#palette-input", Input).value.strip().lower() in c[1].lower()]
        self.dismiss(visible[index][0] if index is not None and index < len(visible) else None)

    def action_dismiss(self) -> None:
        self.dismiss(None)