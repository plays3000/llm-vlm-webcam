import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from vlm_agents_schema import EventRecord


class TestSessionStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = SessionStore(Path(self.tmp.name) / "sessions.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_resume_preserves_history(self):
        sid = self.store.create()
        self.store.append_message(sid, "user", "안녕하세요")
        self.store.append_message(sid, "assistant", "네, 무엇을 도와드릴까요?")
        loaded = self.store.load(sid)
        self.assertEqual(loaded["messages"][0]["content"], "안녕하세요")
        self.assertEqual(loaded["messages"][1]["role"], "assistant")

    def test_list_sessions(self):
        a = self.store.create()
        b = self.store.create()
        ids = {s["id"] for s in self.store.list()}
        self.assertIn(a, ids)
        self.assertIn(b, ids)

    def test_load_unknown_raises(self):
        with self.assertRaises(KeyError):
            self.store.load("nope")

    def test_clear_messages(self):
        sid = self.store.create()
        self.store.append_message(sid, "user", "x")
        self.store.clear(sid)
        self.assertEqual(self.store.load(sid)["messages"], [])


class TestEventLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = EventLedger(Path(self.tmp.name) / "events.db")

    def tearDown(self):
        self.tmp.cleanup()

    def _ev(self, label, detected, start=None, session="a" * 32):
        return EventRecord(session_id=session, label=label, severity="info",
                           reason="근거", detected_at=detected,
                           estimated_start_at=start)

    def test_record_and_query_by_time_range(self):
        self.ledger.record(self._ev("사람", "2026-12-26T10:00:00+09:00"))
        self.ledger.record(self._ev("차량", "2026-12-26T11:00:00+09:00"))
        rows = self.ledger.query(from_="2026-12-26T10:30:00+09:00", session_id="a"*32)
        self.assertEqual([r.label for r in rows], ["차량"])

    def test_first_and_last_seen(self):
        self.ledger.record(self._ev("사람", "2026-12-26T10:00:00+09:00"))
        self.ledger.record(self._ev("사람", "2026-12-26T10:05:00+09:00"))
        first, last, count = self.ledger.first_last("사람", session_id="a"*32)
        self.assertEqual(first, "2026-12-26T10:00:00+09:00")
        self.assertEqual(last, "2026-12-26T10:05:00+09:00")
        self.assertEqual(count, 2)

    def test_search_by_label_text(self):
        self.ledger.record(self._ev("빨간 자동차", "2026-12-26T10:00:00+09:00"))
        self.ledger.record(self._ev("사람", "2026-12-26T10:01:00+09:00"))
        self.assertEqual([r.label for r in self.ledger.search("자동차", session_id="a"*32)], ["빨간 자동차"])

    def test_no_image_columns(self):
        cols = self.ledger.columns()
        for forbidden in ("image", "jpeg", "snapshot", "crop"):
            self.assertNotIn(forbidden, cols)


if __name__ == "__main__":
    unittest.main()