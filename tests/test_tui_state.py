import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.state import (
    format_event_rows,
    format_header,
    format_session_rows,
    format_watch_panel,
)
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore
from vlm_agents_schema import EventRecord


class FakeProvider:
    url = "http://127.0.0.1:8000/v1"
    model = "muse-glimmer-1.5-30b-pi-agent"
    lamp = True
    fps = 2


class TestFormatHeader(unittest.TestCase):
    def test_header_shows_model_and_lamp_state(self):
        text = format_header(FakeProvider(), watch_state="중지", stats=None)
        self.assertIn("muse-glimmer-1.5-30b-pi-agent", text)
        self.assertIn("LAMP", text)
        self.assertIn("fps 2", text)

    def test_header_shows_stats_when_present(self):
        class Stats:
            segments = 12
            sim = 0.98

        text = format_header(FakeProvider(), watch_state="분석 중", stats=Stats())
        self.assertIn("segments 12", text)
        self.assertIn("sim 0.98", text)


class TestFormatEventRows(unittest.TestCase):
    def test_rows_from_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            ledger.record(EventRecord(session_id="a" * 32, label="사람 출현",
                                      severity="warning", reason="근거",
                                      detected_at="2026-12-26T10:02:00+09:00"))
            rows = format_event_rows(ledger, "a" * 32)
            self.assertEqual(rows[0][0], "10:02:00")
            self.assertEqual(rows[0][1], "사람 출현")
            self.assertEqual(rows[0][2], "warning")


class TestFormatSessionRows(unittest.TestCase):
    def test_rows_mark_current(self):
        with tempfile.TemporaryDirectory() as d:
            store = SessionStore(Path(d) / "s.db")
            a = store.create()
            b = store.create()
            rows = format_session_rows(store, current=b)
            self.assertEqual(len(rows), 2)
            self.assertIn("●", rows[-1][0])


class TestFormatWatchPanel(unittest.TestCase):
    def test_panel_shows_rule_and_state(self):
        text = format_watch_panel(rule="사람이 들어왔는가", state="분석 중",
                                  confirm=2, cooldown_sec=60)
        self.assertIn("사람이 들어왔는가", text)
        self.assertIn("분석 중", text)
        self.assertIn("확인 2회", text)


if __name__ == "__main__":
    unittest.main()