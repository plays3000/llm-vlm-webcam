import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from vlm_agents_core.memory import EventLedger
from vlm_agents_core.watch import WatchStateMachine, process_verdict
from vlm_agents_schema import Verdict, WatchRule


class TestWatchFixture(unittest.TestCase):
    def test_all_fixture_cases(self):
        cases = json.loads(Path("tests/fixtures/watch_cases.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["name"]):
                ledger = EventLedger(":memory:")
                machine = WatchStateMachine(WatchRule(
                    prompt="사람이 들어왔는가", confirm=case["confirm"],
                    cooldown_sec=case["cooldown_sec"]))
                fired = []
                for t, state in case["samples"]:
                    if state == "bad":
                        verdict = Verdict("unknown", "판정 형식 오류")
                    else:
                        verdict = Verdict(state, "근거")  # type: ignore[arg-type]
                    record = process_verdict(
                        machine, verdict, monotonic_now=float(t),
                        detected_at=datetime.fromtimestamp(t, tz=timezone.utc).isoformat(),
                        session_id="a" * 32, source="lamp", ledger=ledger)
                    if record is not None:
                        fired.append(t)
                self.assertEqual(fired, case["expected_fired_at"], case["name"])
                self.assertEqual(len(ledger.query(session_id="a" * 32)),
                                 len(case["expected_fired_at"]))


if __name__ == "__main__":
    unittest.main()