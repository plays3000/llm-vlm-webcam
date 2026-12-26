import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.tui_app import VlmAgentsApp
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from tests.test_tui_interactive import FakeProvider


class TestShellMode(unittest.IsolatedAsyncioTestCase):
    async def test_bang_enters_shell_mode_and_runs(self):
        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                composer = ui.query_one("#input")
                await pilot.press("!")
                self.assertTrue(composer.shell_mode)
                composer.text = "echo shell-ok"
                await pilot.press("enter")
                await pilot.pause()
                self.assertFalse(composer.shell_mode)
                text = "".join(str(line) for line in ui.query_one("#chat-view").lines)
                self.assertIn("shell-ok", text)


if __name__ == "__main__":
    unittest.main()