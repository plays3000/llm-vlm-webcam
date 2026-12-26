import unittest

from vlm_agents_schema import EventRecord, Verdict, WatchRule


class TestWatchRule(unittest.TestCase):
    def test_defaults(self):
        r = WatchRule(prompt="사람이 들어왔는가")
        self.assertEqual(r.interval_sec, 5)
        self.assertEqual(r.confirm, 2)
        self.assertEqual(r.cooldown_sec, 60)
        self.assertEqual(r.severity, "info")
        self.assertTrue(r.enabled)

    def test_rejects_bad_interval(self):
        with self.assertRaises(ValueError):
            WatchRule(prompt="x", interval_sec=2)
        with self.assertRaises(ValueError):
            WatchRule(prompt="x", interval_sec=61)

    def test_rejects_empty_and_multiline_prompt(self):
        with self.assertRaises(ValueError):
            WatchRule(prompt="  ")
        with self.assertRaises(ValueError):
            WatchRule(prompt="a\nb")

    def test_rejects_bad_severity_and_confirm(self):
        with self.assertRaises(ValueError):
            WatchRule(prompt="x", severity="fatal")
        with self.assertRaises(ValueError):
            WatchRule(prompt="x", confirm=0)


class TestVerdict(unittest.TestCase):
    def test_parses_plain_json(self):
        v = Verdict.parse('{"state":"yes","summary":"사람이 들어왔습니다"}')
        self.assertEqual(v.state, "yes")
        self.assertEqual(v.summary, "사람이 들어왔습니다")

    def test_parses_fenced_json(self):
        v = Verdict.parse('```json\n{"state":"no","summary":"없음"}\n```')
        self.assertEqual(v.state, "no")

    def test_rejects_unknown_state(self):
        with self.assertRaises(ValueError):
            Verdict.parse('{"state":"maybe","summary":"x"}')

    def test_rejects_missing_summary(self):
        with self.assertRaises(ValueError):
            Verdict.parse('{"state":"yes"}')


class TestEventRecord(unittest.TestCase):
    def test_timestamp_and_text_only(self):
        e = EventRecord(
            session_id="a" * 32,
            label="사람 출현",
            severity="warning",
            reason="문이 열리고 사람이 들어왔습니다",
            detected_at="2026-12-26T10:00:00+09:00",
            estimated_start_at="2026-12-26T09:59:55+09:00",
        )
        self.assertEqual(e.label, "사람 출현")
        self.assertFalse(hasattr(e, "image"))
        self.assertFalse(hasattr(e, "jpeg"))
        self.assertFalse(hasattr(e, "snapshot"))

    def test_rejects_bad_severity(self):
        with self.assertRaises(ValueError):
            EventRecord(
                session_id="a" * 32, label="x", severity="fatal",
                reason="r", detected_at="2026-12-26T10:00:00+09:00",
            )


if __name__ == "__main__":
    unittest.main()