"""Event-detection input dialog: condition, confirm count, cooldown, severity."""
from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import ModalScreen
from textual.widgets import Input, Static


class WatchDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def compose(self) -> ComposeResult:
        yield Static("감지할 이벤트를 입력하세요 (예: 사람이 들어왔는가)")
        yield Input(id="watch-prompt", placeholder="감지 조건 (예: 사람이 들어왔는가)")
        yield Input(id="watch-interval", placeholder="검사 간격 초 (3~60, 기본 5)", value="5")
        yield Input(id="watch-confirm", placeholder="확인 횟수 (1~5, 기본 2)", value="2")
        yield Input(id="watch-cooldown", placeholder="쿨다운 초 (0~600, 기본 60)", value="60")
        yield Input(id="watch-severity", placeholder="심각도 info/warning/critical", value="info")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "watch-prompt":
            return
        self._submit()

    def _submit(self) -> None:
        prompt = self.query_one("#watch-prompt", Input).value.strip()
        if not prompt:
            self.dismiss(None)
            return
        try:
            interval = int(self.query_one("#watch-interval", Input).value or "5")
            confirm = int(self.query_one("#watch-confirm", Input).value or "2")
            cooldown = int(self.query_one("#watch-cooldown", Input).value or "60")
        except ValueError:
            self.dismiss(None)
            return
        if not (3 <= interval <= 60):
            self.dismiss(None)
            return
        if not (1 <= confirm <= 5):
            self.dismiss(None)
            return
        if not (0 <= cooldown <= 600):
            self.dismiss(None)
            return
        severity = self.query_one("#watch-severity", Input).value.strip() or "info"
        if severity not in ("info", "warning", "critical"):
            severity = "info"
        self.dismiss({"prompt": prompt, "interval_sec": interval, "confirm": confirm,
                      "cooldown_sec": cooldown, "severity": severity})

    def action_dismiss(self) -> None:
        self.dismiss(None)