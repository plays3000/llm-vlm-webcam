import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.tui_app import VlmAgentsApp
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from vlm_agents_protocol import LampAskResult, LampStats


class FakeProvider:
    def __init__(self):
        self.url = ""
        self.model = ""
        self.ids = ["muse-glimmer-1.5-30b-pi-agent"]
        self.lamp = True
        self.fps = 2

    async def connect(self, url, model=""):
        self.url = url
        self.model = model or "muse-glimmer-1.5-30b-pi-agent"
        return []

    async def stream_chat(self, req):
        yield "안녕하세요."

    async def lamp_frame(self, req):
        return LampStats(n=1, segments=1, visual=50, sim=0.99)

    async def lamp_ask(self, req):
        return LampAskResult(answer='{"state":"no","summary":"없음"}')

    async def lamp_end(self, session):
        pass


class TestVlmAgentsApp(unittest.IsolatedAsyncioTestCase):
    async def test_mounts_and_submits_chat(self):
        with tempfile.TemporaryDirectory() as d:
            provider = FakeProvider()
            app = App(provider, SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                self.assertIsNotNone(ui.query_one("#chat-view"))
                self.assertIsNotNone(ui.query_one("#event-panel"))
                self.assertIsNotNone(ui.query_one("#input"))
                await app.command("/connect http://127.0.0.1:8000/v1")
                await pilot.pause()
                self.assertEqual(provider.model, "muse-glimmer-1.5-30b-pi-agent")
                self.assertIsNotNone(ui.query_one("#status-header"))

    async def test_command_palette_opens(self):
        with tempfile.TemporaryDirectory() as d:
            provider = FakeProvider()
            app = App(provider, SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                await pilot.press("ctrl+o")
                await pilot.pause()
                self.assertIsNotNone(ui.screen_stack[-1].query_one("#palette-input"))


if __name__ == "__main__":
    unittest.main()