import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.tui_app import VlmAgentsApp
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore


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
        yield "안녕"

    async def lamp_frame(self, req):
        from vlm_agents_protocol import LampStats
        return LampStats(n=1, segments=1, visual=50, sim=0.99)

    async def lamp_ask(self, req):
        from vlm_agents_protocol import LampAskResult
        return LampAskResult(answer='{"state":"no","summary":"없음"}')

    async def lamp_end(self, session):
        pass


class TestCommandRoutes(unittest.IsolatedAsyncioTestCase):
    async def test_palette_no_duplicate_ids_on_ctrl_o(self):
        from vlm_agents_cli.commands import matching_commands, CommandSpec
        with tempfile.TemporaryDirectory() as d:
            provider = FakeProvider()
            app = App(provider, SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            ui = VlmAgentsApp(app)
            async with ui.run_test(size=(100, 30)) as pilot:
                await pilot.press("ctrl+o")
                await pilot.pause()
                # Simulate typing to trigger on_input_changed
                await pilot.press("m")
                await pilot.pause()
                await pilot.press("o")
                await pilot.pause()
                # Verify palette list exists and IDs are unique
                screen = ui.screen_stack[-1]
                view = screen.query_one("#palette-list")
                ids = [child.id for child in view.children]
                # Duplicate IDs would cause Textual to raise DuplicateIds; we check uniqueness
                self.assertEqual(len(ids), len(set(ids)), "Duplicate widget IDs detected in command palette")
                # Verify mapping to CommandSpec works: selection returns a valid command name
                # Ensure at least one item is present
                self.assertGreater(len(ids), 0)

                # Verify filter shrink mapping is correct
                filtered = matching_commands("mo")
                self.assertEqual(len(view.children), len(filtered), "Filtered list length mismatch after narrowing")
                for i, child in enumerate(view.children):
                    spec = getattr(child, "_spec", None)
                    self.assertIsInstance(spec, CommandSpec, "ListItem missing _spec")
                    self.assertEqual(spec.name, filtered[i].name, "CommandSpec mapping incorrect after narrowing")
                    self.assertEqual(spec.usage, filtered[i].usage)

                # Verify filter growth on backspace (no IndexError, IDs stay unique)
                await pilot.press("backspace")
                await pilot.pause()
                view = screen.query_one("#palette-list")
                ids_after = [child.id for child in view.children]
                self.assertEqual(len(ids_after), len(set(ids_after)), "Duplicate IDs after filter growth")
                filtered_grow = matching_commands("m")
                self.assertEqual(len(view.children), len(filtered_grow), "Filtered list length mismatch after growth")
                for i, child in enumerate(view.children):
                    spec = getattr(child, "_spec", None)
                    self.assertIsInstance(spec, CommandSpec)
                    self.assertEqual(spec.name, filtered_grow[i].name, "CommandSpec mapping incorrect after growth")


if __name__ == "__main__":
    unittest.main()