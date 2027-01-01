"""Full-screen Textual application (OpenCode/Hermes layout patterns).

Layout: status header, transcript + collapsible sidebar (wide terminals only),
multi-line composer pinned to the bottom, persistent status line.
"""
from __future__ import annotations

import asyncio
import os
import time
from collections import deque
from pathlib import Path

from textual.app import App as TextualApp, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.events import Click
from textual.widgets import Input, Static

from .app import App, error_text
from .command_palette import CommandPalette
from .commands import matching_commands, split_command
from .dialogs import HelpDialog, McpDialog, ModelDialog, ReasoningDialog, SessionDialog, WatchDialog
from .state import format_header, should_show_sidebar
from .widgets import ChatView, EventPanel, SessionPanel, WatchPanel
from .widgets.composer import Composer, ComposerSubmitted
from .widgets.status_bar import StatusBar


class VlmAgentsApp(TextualApp):
    CSS_PATH = Path(__file__).with_name("theme.tcss")
    TITLE = "vlm-agents"
    BINDINGS = [
        Binding("ctrl+o", "palette", "명령 팔레트"),
        Binding("ctrl+b", "toggle_sidebar", "사이드바 토글"),
        Binding("f1", "help", "도움말"),
        Binding("f2", "detect", "감지 조건 입력"),
        Binding("f3", "terminal", "대화형 터미널"),
        Binding("ctrl+q", "quit", "종료"),
    ]

    def __init__(self, app: App) -> None:
        super().__init__()
        self.agent = app
        self.startup_error = ""
        self._sidebar_explicit: bool | None = None
        self._collapsed: set[str] = set()
        self._busy = False
        self._queue: deque[dict] = deque()
        self._current_turn_task: asyncio.Task | None = None

    def compose(self) -> ComposeResult:
        yield Static(id="status-header")
        with Horizontal(id="main"):
            yield ChatView()
            with Vertical(id="sidebar"):
                yield Static("▾ 이벤트", classes="panel-title", id="title-events")
                yield EventPanel()
                yield Static("▾ 감시", classes="panel-title", id="title-watch")
                yield WatchPanel()
                yield Static("▾ 세션", classes="panel-title", id="title-sessions")
                yield SessionPanel()
        yield Composer()
        yield StatusBar()

    async def on_mount(self) -> None:
        # Sidebar tables must never steal keyboard focus from the composer.
        self.query_one(EventPanel).can_focus = False
        self.query_one(SessionPanel).can_focus = False
        self._apply_sidebar()
        self._welcome()
        self._refresh()
        # DataTables are focusable by default; keep keyboard focus on the composer.
        self.query_one("#input").focus()
        self.run_worker(self._queue_worker_loop(), name="queue_worker", exclusive=False)

    def _welcome(self) -> None:
        chat = self.query_one(ChatView)
        chat.append_system("vlm-agents — Muse Glimmer 1.5 + Radiance LAMP")
        chat.append_system("질문을 입력하거나 Ctrl+O로 명령 팔레트를 여세요. /help 도움말")
        if self.startup_error:
            chat.append_system("자동 연결 실패 · " + self.startup_error)

    def on_resize(self, event) -> None:
        self._apply_sidebar()

    def _apply_sidebar(self) -> None:
        sidebar = self.query_one("#sidebar")
        sidebar.display = should_show_sidebar(self.size.width, explicit=self._sidebar_explicit)

    def action_toggle_sidebar(self) -> None:
        self._sidebar_explicit = not self.query_one("#sidebar").display
        self._apply_sidebar()

    def on_click(self, event: Click) -> None:
        if isinstance(event.control, Static) and event.control.has_class("panel-title"):
            panel_id = event.control.id.removeprefix("title-")
            widget = {"events": EventPanel, "watch": WatchPanel, "sessions": SessionPanel}[panel_id]
            target = self.query_one(widget)
            target.display = not target.display
            event.control.update(("▾ " if target.display else "▸ ") + event.control.renderable)

    def _tick_status(self) -> None:
        if len(self.screen_stack) > 1:
            return
        try:
            bar = self.query_one(StatusBar)
        except Exception:  # noqa: BLE001 - shutting down
            return
        bar.advance(model=self.agent.provider.model, watch_state=self.agent.state,
                    event_count=self.agent.ledger.count(self.agent.session_id),
                    reasoning_effort=getattr(self.agent, "reasoning_effort", "low"))

    def _refresh(self) -> None:
        if len(self.screen_stack) > 1:
            return
        try:
            self.query_one("#status-header", Static)
        except Exception:  # noqa: BLE001 - shutting down
            return
        stats = getattr(getattr(self.agent, "watcher", None), "last_stats", None)
        self.query_one("#status-header", Static).update(
            format_header(self.agent.provider, watch_state=self.agent.state, stats=stats))
        self.query_one(EventPanel).refresh_from(self.agent.ledger, self.agent.session_id)
        self.query_one(WatchPanel).refresh_from(rule=self.agent.rule, state=self.agent.state)
        self.query_one(SessionPanel).refresh_from(self.agent.sessions, current=self.agent.session_id)

    async def _queue_worker_loop(self) -> None:
        while True:
            if not self._queue:
                await asyncio.sleep(0.05)
                continue
            # Enforce max 8 items
            while len(self._queue) > 8:
                dropped = self._queue.popleft()
                self.query_one(ChatView).append_system(f"대기열 초과, 입력 버림: {dropped['text'][:30]}")
            item = self._queue.popleft()
            self._current_turn_task = asyncio.create_task(self._process_item(item))
            try:
                await self._current_turn_task
            except asyncio.CancelledError:
                self.query_one(ChatView).append_system("턴이 취소되었습니다")
            finally:
                self._current_turn_task = None
                self._refresh()

    async def _process_item(self, item: dict) -> None:
        line = item["text"]
        chat = self.query_one(ChatView)
        if not line.startswith("/"):
            chat.append_user(line)
        self.query_one(StatusBar).set_busy(True)
        self.agent.on_chunk = chat.stream_chunk
        self.agent.on_notice = chat.append_system
        try:
            await self.agent.command(line)
        except asyncio.CancelledError:
            # Cancellation is handled by task cancellation
            raise
        except Exception as exc:  # noqa: BLE001
            chat.append_system("오류 · " + error_text(exc))
        finally:
            self.agent.on_chunk = None
            self.agent.on_notice = None
            chat.flush()
            self.query_one(StatusBar).set_busy(False)

    async def on_composer_submitted(self, event: ComposerSubmitted) -> None:
        line = event.text.strip()
        if not line:
            return
        if event.shell:
            await self._run_shell_line(line)
            return
        if line in ("/quit", "/exit"):
            self.exit()
            return
        first, rest = split_command(line)
        # Immediate UI commands
        if first == "/reasoning" and not rest:
            self.push_screen(ReasoningDialog(self.agent.reasoning_effort), self._apply_reasoning)
            return
        if first == "/help":
            self.push_screen(HelpDialog(query=rest))
            return
        if first == "/cancel":
            if self._current_turn_task and not self._current_turn_task.done():
                self._current_turn_task.cancel()
                self.query_one(ChatView).append_system("현재 턴 취소됨")
            else:
                self.query_one(ChatView).append_system("취소할 턴이 없습니다")
            return
        # Enqueue chat/command with owner and input type
        if len(self._queue) >= 8:
            self.query_one(ChatView).append_system("대기열이 가득 찼습니다 (최대 8건)")
            return
        owner_id = self.agent.session_id
        input_type = "command" if line.startswith("/") else "chat"
        item = {
            "text": line,
            "owner_id": owner_id,
            "input_type": input_type,
            "model_at_start": self.agent.provider.model,
            "effort_at_start": self.agent.reasoning_effort,
        }
        self._queue.append(item)
        self.query_one(ChatView).append_system(f"대기열에 추가됨 ({len(self._queue)}건)")

    async def _run_shell_line(self, command: str) -> None:
        from vlm_agents_core.shell import ShellManager, ShellRequest

        manager = getattr(self.agent, "_shell_manager", None)
        if manager is None:
            manager = ShellManager()
            self.agent._shell_manager = manager
        try:
            info = await manager.start(self.agent.session_id,
                                       ShellRequest(command, Path.cwd()))
            page = manager.output(self.agent.session_id, info.id)
            self.query_one(ChatView).append_system(
                f"[{info.id}] {info.status} exit={info.exit_code}\n{page.output}")
        except Exception as exc:  # noqa: BLE001
            self.query_one(ChatView).append_system("셸 오류 · " + error_text(exc))

    async def _run_line(self, line: str) -> None:
        chat = self.query_one(ChatView)
        if not line.startswith("/"):
            chat.append_user(line)
        self._busy = True
        self.query_one(StatusBar).set_busy(True)
        self.agent.on_chunk = chat.stream_chunk
        self.agent.on_notice = chat.append_system
        try:
            await self.agent.command(line)
        except Exception as exc:  # noqa: BLE001 - surface errors in UI, keep app alive
            chat.append_system("오류 · " + error_text(exc))
        finally:
            self.agent.on_chunk = None
            self.agent.on_notice = None
            chat.flush()
            self._busy = False
            self.query_one(StatusBar).set_busy(False)
        self._refresh()
        while self._queue:
            await self._run_line(self._queue.popleft())

    async def _dispatch_input(self, line: str, *, shell: bool = False) -> None:
        line = line.strip()
        if not line:
            return
        if shell:
            await self._run_shell_line(line)
            return
        if line in ("/quit", "/exit"):
            self.exit()
            return
        first, rest = split_command(line)
        # UI commands centralized
        if first == "/reasoning":
            if not rest:
                self.push_screen(ReasoningDialog(self.agent.reasoning_effort), self._apply_reasoning)
                return
            from vlm_agents_schema import parse_reasoning
            try:
                value = parse_reasoning(rest)
                self.agent.reasoning_effort = value
                self.query_one(ChatView).append_system(f"추론 단계 {value} · 다음 요청부터 적용")
            except ValueError as exc:
                self.query_one(ChatView).append_system(f"오류 · {exc} (현재 {self.agent.reasoning_effort} 유지)")
            return
        if first == "/help":
            self.push_screen(HelpDialog(query=rest))
            return
        if first == "/model":
            if rest:
                self.run_worker(self.agent.command("/model " + rest), exclusive=False)
            else:
                self.push_screen(ModelDialog(self.agent.provider.ids, self.agent.provider.model), lambda m: self._apply_model(m))
            return
        if first == "/sessions":
            self.push_screen(SessionDialog(self.agent.sessions.list(), self.agent.session_id), self._apply_session)
            return
        if first == "/rule":
            if rest:
                self.run_worker(self.agent.command("/rule " + rest), exclusive=False)
            else:
                self.query_one(ChatView).append_system("조건 · " + (self.agent.rule or "미설정"))
            return
        if first == "/detect":
            if rest:
                self.run_worker(self.agent.command("/detect " + rest), exclusive=False)
            else:
                self.push_screen(WatchDialog(), self._apply_detect)
            return
        if first == "/terminal":
            await self.action_terminal()
            return
        if first == "/mcp":
            self.push_screen(McpDialog(self.agent.session_id))
            return
        if first == "/cancel":
            if self._current_turn_task and not self._current_turn_task.done():
                self._current_turn_task.cancel()
                self.query_one(ChatView).append_system("현재 턴 취소됨")
            else:
                self.query_one(ChatView).append_system("취소할 턴이 없습니다")
            return
        # Enqueue chat/command
        if len(self._queue) >= 8:
            self.query_one(ChatView).append_system("대기열이 가득 찼습니다 (최대 8건)")
            return
        owner_id = self.agent.session_id
        input_type = "command" if line.startswith("/") else "chat"
        item = {
            "text": line,
            "owner_id": owner_id,
            "input_type": input_type,
            "model_at_start": self.agent.provider.model,
            "effort_at_start": self.agent.reasoning_effort,
        }
        self._queue.append(item)
        self.query_one(ChatView).append_system(f"대기열에 추가됨 ({len(self._queue)}건)")

    def action_palette(self) -> None:
        async def on_pick(command: str | None) -> None:
            if not command:
                return
            # Command from palette is CommandSpec.name only, route through central dispatcher
            await self._dispatch_input(command)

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

    def _apply_rule(self, rule) -> None:
        if isinstance(rule, dict):
            rule = rule.get("prompt", "")
        if rule:
            self.run_worker(self.agent.command("/rule " + rule), exclusive=False)

    def _apply_detect(self, spec) -> None:
        if isinstance(spec, dict) and spec.get("prompt"):
            from vlm_agents_schema import WatchRule
            rule = WatchRule(
                prompt=spec["prompt"],
                interval_sec=int(spec.get("interval_sec", 5)),
                confirm=int(spec.get("confirm", 2)),
                cooldown_sec=int(spec.get("cooldown_sec", 60)),
                severity=str(spec.get("severity", "info"))
            )
            self.agent.set_rule(rule)
            self.run_worker(self.agent.start_watch(), exclusive=False)
        elif isinstance(spec, str) and spec:
            self.run_worker(self.agent.command("/detect " + spec), exclusive=False)

    def action_detect(self) -> None:
        self.push_screen(WatchDialog(), self._apply_detect)

    def _apply_session(self, session_id: str | None) -> None:
        if session_id and session_id != self.agent.session_id:
            self.agent.session_id = session_id
            self.query_one(ChatView).append_system(f"세션 전환: {session_id[:8]}")
            self._refresh()

    def _apply_reasoning(self, value: str | None) -> None:
        if not value:
            return
        self.agent.reasoning_effort = value
        self.query_one(ChatView).append_system(f"추론 단계 {value} · 다음 요청부터 적용")
        self.query_one("#input").focus()

    def action_help(self) -> None:
        self.push_screen(HelpDialog())

    async def action_terminal(self) -> None:
        """Hand control to a local PTY shell, then restore the TUI."""
        if os.name != "posix":
            self.query_one(ChatView).append_system("/terminal은 POSIX 전용입니다. /shell을 사용하세요.")
            return
        from vlm_agents_core.terminal_pty import TerminalPty

        pty = TerminalPty()
        try:
            with self.suspend():
                await pty.open(self.size.width, self.size.height)
                await pty.wait()
        except Exception as exc:  # noqa: BLE001
            self.query_one(ChatView).append_system("터미널 오류 · " + error_text(exc))
            return
        finally:
            await pty.close()