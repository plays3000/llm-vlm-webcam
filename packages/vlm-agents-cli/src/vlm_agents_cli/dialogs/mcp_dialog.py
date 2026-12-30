from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Static

from vlm_agents_core.event_tools import EVENT_TOOLS


class McpDialog(ModalScreen):
    BINDINGS = [Binding("escape", "dismiss", "닫기")]

    def __init__(self, session_id: str | None = None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session_id = session_id

    def compose(self) -> ComposeResult:
        lines = ["MCP 도구 (이벤트 원장, 읽기 전용)"]
        for tool in EVENT_TOOLS:
            lines.append(f"· {tool['name']} – {tool['description']}")
        lines.append("")
        if self.session_id:
            cmd = f"vlm-agents mcp --session {self.session_id}"
        else:
            cmd = "vlm-agents mcp --session <32자리 세션>"
        lines.append("실행 예시:")
        lines.append(cmd)
        with VerticalScroll():
            yield Static("\n".join(lines))

    def action_dismiss(self) -> None:
        self.dismiss(None)