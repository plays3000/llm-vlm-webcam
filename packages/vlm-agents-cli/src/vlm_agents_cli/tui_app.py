"""Full-screen Textual application (OpenCode packages/tui analogue)."""
from __future__ import annotations

from pathlib import Path

from textual.app import App as TextualApp, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, Static

from .app import App, error_text
from .command_palette import CommandPalette
from .dialogs import HelpDialog, McpDialog, ModelDialog, SessionDialog, WatchDialog
from .state import format_header
from .widgets import ChatView, EventPanel, SessionPanel, WatchPanel


class VlmAgentsApp(TextualApp):
    CSS_PATH = Path(__file__).with_name("theme.tcss")
    TITLE = "vlm-agents"
    BINDINGS = [
        Binding("ctrl+o", "palette", "명령 팔레트"),
        Binding("ctrl+q", "quit", "종료"),
        Binding("f1", "help", "도움말"),
    ]

    def __init__(self, app: App) -> None:
        super().__init__()
        self.agent = app

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Static(id="status-header")
        with Horizontal(id="main"):
            yield ChatView()
            with Vertical(id="sidebar"):
                yield Static("이벤트", classes="panel-title")
                yield EventPanel()
                yield Static("감시", classes="panel-title")
                yield WatchPanel()
                yield Static("세션", classes="panel-title")
                yield SessionPanel()
        yield Input(id="input", placeholder="질문 입력 (슬래시 명령 가능)")
        yield Footer()

    async def on_mount(self) -> None:
        self._refresh()
        self.set_interval(0.5, self._refresh)

    def _refresh(self) -> None:
        if len(self.screen_stack) > 1:  # modal dialog open: main widgets are hidden
            return
        stats = getattr(getattr(self.agent, "watcher", None), "last_stats", None)
        self.query_one("#status-header", Static).update(
            format_header(self.agent.provider, watch_state=self.agent.state, stats=stats))
        self.query_one(EventPanel).refresh_from(self.agent.ledger)
        self.query_one(WatchPanel).refresh_from(rule=self.agent.rule, state=self.agent.state)
        self.query_one(SessionPanel).refresh_from(self.agent.sessions, current=self.agent.session_id)

    async def on_input_submitted(self, event: Input.Submitted) -> None:
        line = event.value.strip()
        event.input.clear()
        if not line:
            return
        if line in ("/quit", "/exit"):
            self.exit()
            return
        chat = self.query_one(ChatView)
        if not line.startswith("/"):
            chat.append_user(line)
        self.agent.on_chunk = chat.append_assistant
        try:
            await self.agent.command(line)
        except Exception as exc:  # noqa: BLE001 - surface errors in UI, keep app alive
            chat.append_system("오류 · " + error_text(exc))
        finally:
            self.agent.on_chunk = None
        self._refresh()

    def action_palette(self) -> None:
        async def on_pick(command: str | None) -> None:
            if not command:
                return
            if command.startswith("/model"):
                self.push_screen(ModelDialog(self.agent.provider.ids, self.agent.provider.model),
                                 lambda model: self._apply_model(model))
            elif command.startswith("/rule"):
                self.push_screen(WatchDialog(), self._apply_rule)
            elif command.startswith("/sessions"):
                self.push_screen(SessionDialog(self.agent.sessions.list(), self.agent.session_id),
                                 self._apply_session)
            elif command == "/mcp":
                self.push_screen(McpDialog())
            elif command == "/help":
                self.push_screen(HelpDialog())
            else:
                self.run_worker(self._run_command(command), exclusive=False)

        self.push_screen(CommandPalette(), on_pick)

    async def _run_command(self, command: str) -> None:
        try:
            await self.agent.command(command)
        except Exception as exc:  # noqa: BLE001
            self.query_one(ChatView).append_system("오류 · " + error_text(exc))
        self._refresh()

    def _apply_model(self, model: str | None) -> None:
        if model:
            self.run_worker(self.agent.command("/model " + model), exclusive=False)

    def _apply_rule(self, rule: str | None) -> None:
        if rule:
            self.run_worker(self.agent.command("/rule " + rule), exclusive=False)

    def _apply_session(self, session_id: str | None) -> None:
        if session_id and session_id != self.agent.session_id:
            self.agent.session_id = session_id
            self.query_one(ChatView).append_system(f"세션 전환: {session_id[:8]}")
            self._refresh()

    def action_help(self) -> None:
        self.push_screen(HelpDialog())