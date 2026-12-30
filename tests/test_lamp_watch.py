import asyncio
import unittest
from datetime import datetime, timezone

from vlm_agents_core.lamp_watch import LampWatcher
from vlm_agents_core.memory import EventLedger
from vlm_agents_protocol import LampAskResult, LampStats
from vlm_agents_schema import Verdict, WatchRule


class FakeProvider:
    def __init__(self, answers):
        self.answers = list(answers)
        self.frames = []
        self.ended = []

    async def lamp_frame(self, req):
        self.frames.append(req)
        return LampStats(n=len(self.frames), segments=1, visual=50, sim=0.99)

    async def lamp_ask(self, req):
        return LampAskResult(answer=self.answers.pop(0), finish_reason="stop", stats={})

    async def lamp_end(self, session):
        self.ended.append(session)


class TestLampWatcher(unittest.TestCase):
    def _watcher(self, provider, ledger=None, **kw):
        return LampWatcher(provider, ledger or EventLedger(":memory:"),
                           WatchRule(prompt="사람이 들어왔는가", **kw))

    def test_push_frame_uses_448x336_lamp_frame(self):
        p = FakeProvider([])
        w = self._watcher(p)
        asyncio.run(w.push_frame("aGVsbG8="))
        self.assertEqual(len(p.frames), 1)
        self.assertEqual(p.frames[0].jpeg, "aGVsbG8=")

    def test_check_fires_after_confirm_and_records_event(self):
        p = FakeProvider(['{"state":"yes","summary":"사람이 들어왔습니다"}',
                          '{"state":"yes","summary":"사람이 들어왔습니다"}'])
        ledger = EventLedger(":memory:")
        w = self._watcher(p, ledger, confirm=2, cooldown_sec=0)
        asyncio.run(w.push_frame("eA=="))
        self.assertFalse(asyncio.run(w.check(monotonic_now=1000.0)))
        self.assertTrue(asyncio.run(w.check(monotonic_now=1001.0)))
        rows = ledger.query(session_id=w.owner_session_id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].label, "사람이 들어왔는가")
        self.assertEqual(rows[0].source, "lamp")
        self.assertTrue(rows[0].detected_at.endswith("+00:00"))

    def test_check_uses_max_tokens_256_and_verdict_prompt(self):
        seen = {}

        class Spy(FakeProvider):
            async def lamp_ask(self, req):
                seen["max_tokens"] = req.max_tokens
                seen["question"] = req.question
                return LampAskResult(answer='{"state":"no","summary":"없음"}')

        w = self._watcher(Spy([]), confirm=1)
        asyncio.run(w.check(monotonic_now=0.0))
        self.assertEqual(seen["max_tokens"], 256)
        self.assertIn("사람이 들어왔는가", seen["question"])
        self.assertIn("JSON", seen["question"])

    def test_stop_calls_lamp_end(self):
        p = FakeProvider([])
        w = self._watcher(p)
        asyncio.run(w.stop())
        self.assertEqual(p.ended, [w.session])


if __name__ == "__main__":
    unittest.main()