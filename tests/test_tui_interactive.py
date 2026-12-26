import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.dialogs import HelpDialog, McpDialog, ModelDialog, SessionDialog, WatchDialog
from vlm_agents_cli.tui_app import VlmAgentsApp
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from vlm_agents_protocol import LampAskResult, LampStats


class FakeProvider:
    def __init__(self):
        self.url = ""
        self.model = ""
        self.ids = ["muse-glimmer-1.5-30b-pi-agent", "qwen4-35b-a3b"]
        self.lamp = True
        self.fps = 2

    async def connect(self, url, model=""):
        self.url = url
        self.model = model or "muse-glimmer-1.5-30b-pi-agent"
        return []

    async def stream_chat(self, req):
        yield "안녕하세요."
        yield "무엇을 도와드릴까요?"

    async def lamp_frame(self, req):
        return LampStats(n=1, segments=1, visual=50, sim=0.99)

    async def lamp_ask(self, req):
        return LampAskResult(answer='{"state":"no","summary":"없음"}')

    async def lamp_end(self, session):
        pass


def _make_app(tmp):
    provider = FakeProvider()
    app = App(provider, SessionStore(Path(tmp) / "s.db"), EventLedger(Path(tmp) / "e.db"),
              out=lambda *a, **k: None)
    return provider, app


class TestInteractiveTUI(unittest.IsolatedAsyncioTestCase):
    async def test_submit_chat_renders_in_chat_view(self):
        with tempfile.TemporaryDirectory() as d:
            provider, app = _make_app(d)
            await app.command("/connect http://127.0.0.1:8000/v1")
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.query_one("#input").value = "안녕"
                await pilot.press("enter")
                await pilot.pause()
                chat = ui.query_one("#chat-view")
                self.assertIn("안녕하세요", "".join(str(line) for line in chat.lines))

    async def test_model_dialog_selects_model(self):
        with tempfile.TemporaryDirectory() as d:
            provider, app = _make_app(d)
            await app.command("/connect http://127.0.0.1:8000/v1")
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.push_screen(ModelDialog(provider.ids, provider.model),
                               lambda model: ui._apply_model(model))
                await pilot.pause()
                await pilot.press("down", "enter")
                await pilot.pause()
                self.assertEqual(provider.model, "qwen4-35b-a3b")

    async def test_watch_dialog_sets_rule(self):
        with tempfile.TemporaryDirectory() as d:
            provider, app = _make_app(d)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.push_screen(WatchDialog(), ui._apply_rule)
                await pilot.pause()
                ui.screen.query_one("#watch-prompt").value = "사람이 들어왔는가"
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(app.rule, "사람이 들어왔는가")

    async def test_session_dialog_switches_session(self):
        with tempfile.TemporaryDirectory() as d:
            provider, app = _make_app(d)
            other = app.sessions.create()
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.push_screen(SessionDialog(app.sessions.list(), app.session_id),
                               ui._apply_session)
                await pilot.pause()
                await pilot.press("down", "enter")
                await pilot.pause()
                self.assertEqual(app.session_id, other)

    async def test_help_and_mcp_dialogs_open(self):
        with tempfile.TemporaryDirectory() as d:
            provider, app = _make_app(d)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.push_screen(HelpDialog())
                await pilot.pause()
                self.assertIsInstance(ui.screen_stack[-1], HelpDialog)
                await pilot.press("escape")
                await pilot.pause()
                ui.push_screen(McpDialog())
                await pilot.pause()
                self.assertIsInstance(ui.screen_stack[-1], McpDialog)


if __name__ == "__main__":
    unittest.main()