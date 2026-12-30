import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.lamp_watch import LampWatcher
from vlm_agents_core.memory import EventLedger
from vlm_agents_schema import WatchRule


class FakeProvider:
    def __init__(self, answers):
        self.answers = list(answers)
        self.frames = []
        self.ended = []

    async def lamp_frame(self, req):
        self.frames.append(req)
        from vlm_agents_protocol import LampStats
        return LampStats(n=len(self.frames), segments=1, visual=50, sim=0.99)

    async def lamp_ask(self, req):
        return type("R", (), {"answer": self.answers.pop(0)})()

    async def lamp_end(self, session):
        self.ended.append(session)


class TestOwnerSession(unittest.TestCase):
    def test_transport_session_separate_from_owner(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            provider = FakeProvider(['{"state":"yes","summary":"사람"}'])
            owner = "a" * 32
            w = LampWatcher(provider, ledger, WatchRule(prompt="사람", confirm=1),
                            owner_session_id=owner)
            asyncio.run(w.push_frame("eA=="))
            self.assertTrue(asyncio.run(w.check(monotonic_now=1000.0)))
            # transport id is used for frame/ask/end only
            self.assertEqual(provider.frames[0].session, w.session)
            self.assertNotEqual(w.session, owner)
            # event is recorded under the owner session
            rows = ledger.query(session_id=owner)
            self.assertEqual(len(rows), 1)
            self.assertEqual(ledger.query(session_id="b" * 32), [])
            asyncio.run(w.stop())
            self.assertEqual(provider.ended, [w.session])


class TestMemoryCount(unittest.TestCase):
    def test_count_by_session(self):
        with tempfile.TemporaryDirectory() as d:
            from vlm_agents_schema import EventRecord
            ledger = EventLedger(Path(d) / "e.db")
            for label in ("A", "A", "B"):
                ledger.record(EventRecord(session_id="a" * 32 if label == "A" else "b" * 32,
                                          label=label, severity="info", reason="r",
                                          detected_at="2026-12-26T10:00:00+09:00"))
            self.assertEqual(ledger.count("a" * 32), 2)
            self.assertEqual(ledger.count("b" * 32), 1)


if __name__ == "__main__":
    unittest.main()