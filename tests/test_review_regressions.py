"""Regression tests for P0 parallel fixes."""
import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.memory import EventLedger
from vlm_agents_schema import EventRecord


def _ev(session_id, label, detected):
    return EventRecord(
        session_id=session_id,
        label=label,
        severity="info",
        reason="reason",
        detected_at=detected,
    )


class TestCrossSessionLeak(unittest.TestCase):
    def test_query_respects_session_id_and_limit(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            sid_a = "a" * 32
            sid_b = "b" * 32
            # Session A has 2 events
            for i in range(2):
                ledger.record(_ev(sid_a, "A", f"2026-12-26T10:{i:02d}:00+09:00"))
            # Session B has 30 events, newer
            for i in range(30):
                ledger.record(_ev(sid_b, "B", f"2026-12-26T11:{i:02d}:00+09:00"))
            # Query session A with limit 10
            rows = ledger.query(session_id=sid_a, limit=10)
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(r.session_id == sid_a for r in rows))
            self.assertTrue(all(r.label == "A" for r in rows))
            # Ensure no B events leak
            self.assertFalse(any(r.label == "B" for r in rows))

    def test_limit_applied_after_session_filter(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            sid_a = "a" * 32
            sid_b = "b" * 32
            # Session A has 5 events
            for i in range(5):
                ledger.record(_ev(sid_a, "A", f"2026-12-26T10:{i:02d}:00+09:00"))
            # Session B has 100 events
            for i in range(100):
                ledger.record(_ev(sid_b, "B", f"2026-12-26T12:{i:02d}:00+09:00"))
            rows = ledger.query(session_id=sid_a, limit=3)
            self.assertEqual(len(rows), 3)
            self.assertTrue(all(r.session_id == sid_a for r in rows))
            # The three most recent A events should be returned
            self.assertEqual([r.label for r in rows], ["A", "A", "A"])


if __name__ == "__main__":
    unittest.main()