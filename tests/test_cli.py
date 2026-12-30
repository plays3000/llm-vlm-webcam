import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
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
        self.frames = []
        self.ended = []
        self._answers = ['{"state":"yes","summary":"사람이 들어왔습니다"}']

    async def connect(self, url, model=""):
        self.url = url
        self.model = model or "muse-glimmer-1.5-30b-pi-agent"
        return []

    async def stream_chat(self, req):
        yield "안녕하세요."

    async def lamp_frame(self, req):
        self.frames.append(req)
        return LampStats(n=len(self.frames), segments=1, visual=50, sim=0.99)

    async def lamp_ask(self, req):
        return LampAskResult(answer=self._answers.pop(0) if self._answers else
                             '{"state":"no","summary":"없음"}')

    async def lamp_end(self, session):
        self.ended.append(session)


class TestApp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.provider = FakeProvider()
        self.app = App(self.provider, SessionStore(Path(self.tmp.name) / "s.db"),
                       EventLedger(Path(self.tmp.name) / "e.db"), out=lambda *a, **k: None)

    def tearDown(self):
        self.tmp.cleanup()

    def test_connect_selects_glimmer_model(self):
        asyncio.run(self.app.command("/connect http://127.0.0.1:8000/v1"))
        self.assertEqual(self.provider.model, "muse-glimmer-1.5-30b-pi-agent")

    def test_plain_chat_persists_history(self):
        asyncio.run(self.app.command("/connect http://127.0.0.1:8000/v1"))
        asyncio.run(self.app.command("안녕"))
        messages = self.app.sessions.load(self.app.session_id)["messages"]
        self.assertEqual([m["role"] for m in messages], ["user", "assistant"])

    def test_watch_lamp_fires_event_and_stop_ends(self):
        asyncio.run(self.app.command("/connect http://127.0.0.1:8000/v1"))
        asyncio.run(self.app.command("/rule 사람이 들어왔는가"))

        async def frames():
            yield "eA=="
            yield "eQ=="

        from vlm_agents_schema import WatchRule
        self.app.set_rule(WatchRule(prompt="사람이 들어왔는가", interval_sec=3, confirm=1))
        asyncio.run(self.app.run_watch(frames()))
        rows = self.app.ledger.query(session_id=self.app.session_id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].source, "lamp")
        asyncio.run(self.app.command("/stop"))
        self.assertEqual(len(self.provider.ended), 1)


if __name__ == "__main__":
    unittest.main()