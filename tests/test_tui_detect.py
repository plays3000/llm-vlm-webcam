import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.dialogs import WatchDialog
from vlm_agents_cli.tui_app import VlmAgentsApp
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from tests.test_tui_interactive import FakeProvider


class TestFocusAndDetect(unittest.IsolatedAsyncioTestCase):
    async def test_composer_has_initial_focus(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)):
                self.assertEqual(ui.focused.id, "input")

    async def test_detect_dialog_returns_spec_and_sets_rule(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            started = []

            async def fake_start():
                started.append(True)

            app.start_watch = fake_start
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                ui.push_screen(WatchDialog(), ui._apply_detect)
                await pilot.pause()
                ui.screen.query_one("#watch-prompt").value = "차량이 진입했는가"
                ui.screen.query_one("#watch-confirm").value = "3"
                ui.screen.query_one("#watch-cooldown").value = "30"
                ui.screen.query_one("#watch-severity").value = "warning"
                await pilot.press("enter")
                await pilot.pause()
                self.assertEqual(app.rule, "차량이 진입했는가")
                self.assertEqual(app.watch_rule.confirm, 3)
                self.assertEqual(app.watch_rule.cooldown_sec, 30)
                self.assertEqual(app.watch_rule.severity, "warning")
                self.assertEqual(started, [True])

    async def test_detect_command_sets_rule_and_starts(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            started = []

            async def fake_start():
                started.append(True)

            app.start_watch = fake_start
            await app.command("/detect 사람이 들어왔는가")
            self.assertEqual(app.rule, "사람이 들어왔는가")
            self.assertEqual(started, [True])


if __name__ == "__main__":
    unittest.main()