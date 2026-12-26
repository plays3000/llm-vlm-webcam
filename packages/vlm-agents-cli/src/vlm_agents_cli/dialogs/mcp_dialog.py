from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Static

_TOOLS = ("search_events", "get_timeline", "get_identity_history")


class McpDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static(
                "MCP 도구 (이벤트 원장, 읽기 전용)\n"
                + "\n".join(f"· {t}" for t in _TOOLS)
                + "\n\n연결: vlm-agents mcp --session <32자리 세션>\n"
                "세션을 지정하지 않으면 전체 원장을 읽습니다.")

    def action_dismiss(self) -> None:
        self.dismiss(None)