import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_cli.tui import _argv_action
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore


class StreamProvider:
    def __init__(self):
        self.url = "http://127.0.0.1:8000/v1"
        self.model = "muse-glimmer-1.5-30b-pi-agent"
        self.ids = ["muse-glimmer-1.5-30b-pi-agent"]
        self.lamp = True
        self.fps = 2

    async def stream_chat(self, req):
        yield "안녕"
        yield "하세요."


class TestOnChunk(unittest.TestCase):
    def test_chunks_go_to_callback_not_stdout(self):
        with tempfile.TemporaryDirectory() as d:
            chunks = []
            app = App(StreamProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None,
                      on_chunk=chunks.append)
            asyncio.run(app.command("안녕"))
            self.assertEqual("".join(chunks), "안녕하세요.")
            self.assertEqual(app.sessions.load(app.session_id)["messages"][-1]["content"],
                             "안녕하세요.")


class TestArgvAction(unittest.TestCase):
    def test_mcp_and_help(self):
        self.assertEqual(_argv_action(["vlm-agents", "mcp"]), "mcp")
        self.assertEqual(_argv_action(["vlm-agents", "--help"]), "help")
        self.assertEqual(_argv_action(["vlm-agents"]), "repl")


if __name__ == "__main__":
    unittest.main()