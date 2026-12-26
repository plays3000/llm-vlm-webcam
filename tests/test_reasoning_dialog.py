import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.dialogs import ReasoningDialog
from vlm_agents_cli.tui_app import VlmAgentsApp
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from tests.test_tui_interactive import FakeProvider


class TestReasoningDialog(unittest.IsolatedAsyncioTestCase):
    async def test_aliases_open_dialog_and_apply(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                for alias in ("/reasinging", "/reasoning", "/thinking"):
                    ui.query_one("#input").text = alias
                    await pilot.press("enter")
                    await pilot.pause()
                    self.assertIsInstance(ui.screen_stack[-1], ReasoningDialog)
                    await pilot.press("escape")
                    await pilot.pause()
            self.assertEqual(app.reasoning_effort, "low")

    async def test_select_high(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.push_screen(ReasoningDialog("low"), ui._apply_reasoning)
                await pilot.pause()
                await pilot.press("down", "down", "enter")
                await pilot.pause()
                self.assertEqual(app.reasoning_effort, "high")

    async def test_invalid_value_keeps_current(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            await app.command("/reasoning turbo")
            self.assertEqual(app.reasoning_effort, "low")


if __name__ == "__main__":
    unittest.main()