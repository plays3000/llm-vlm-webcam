"""Reasoning-effort picker (OpenCode ModelDialog pattern)."""
from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import ListItem, ListView, Static

from vlm_agents_schema import REASONING_LEVELS

_HINT = {
    "none": "추론 비활성 요청",
    "minimal": "최소한의 추론",
    "low": "낮음 · 기본값",
    "medium": "중간",
    "high": "높음 · 복잡한 분석",
    "xhigh": "가장 높음 · 지원 모델 한정",
}


class ReasoningDialog(ModalScreen):
    BINDINGS = [Binding("escape", "cancel", "취소")]

    def __init__(self, current: str) -> None:
        super().__init__()
        self.current = current if current in REASONING_LEVELS else "low"

    def compose(self) -> ComposeResult:
        with Vertical(id="reasoning-box"):
            yield Static(f"추론 단계 선택  ·  현재 {self.current}", markup=False)
            yield ListView(*[
                ListItem(Static(
                    f"{'●' if level == self.current else '○'} {level:<8} {_HINT[level]}",
                    markup=False), id=f"effort-{level}")
                for level in REASONING_LEVELS
            ], id="reasoning-list")
            yield Static("↑↓ 이동  Enter 적용  Esc 취소 · 모델별 지원 차이", markup=False)

    def on_mount(self) -> None:
        view = self.query_one("#reasoning-list", ListView)
        view.index = REASONING_LEVELS.index(self.current)
        view.focus()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        index = event.list_view.index
        if index is not None:
            self.dismiss(REASONING_LEVELS[index])

    def action_cancel(self) -> None:
        self.dismiss(None)