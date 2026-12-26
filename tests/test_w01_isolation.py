import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.memory import EventLedger
from vlm_agents_core.permission import PermissionGate
from vlm_agents_core.tool import ToolRegistry, run_tool_loop
from vlm_agents_schema import EventRecord, WatchRule
from vlm_agents_server.handlers import ApiHandlers


def _ev(session, label, detected):
    return EventRecord(session_id=session, label=label, severity="info",
                       reason="r", detected_at=detected)


class TestSessionIsolation(unittest.TestCase):
    def test_events_filtered_by_session(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            ledger.record(_ev("a" * 32, "A", "2026-12-26T10:00:00+09:00"))
            ledger.record(_ev("b" * 32, "B", "2026-12-26T10:00:00+09:00"))
            self.assertEqual([r.label for r in ledger.query(session_id="a" * 32)], ["A"])
            status, body = asyncio.run(ApiHandlers(ledger).events({"session": "a" * 32}))
            self.assertEqual(status, 200)
            self.assertEqual([r["label"] for r in body["events"]], ["A"])

    def test_limit_returns_most_recent_first_then_display_order(self):
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            for i, t in enumerate(["10:00", "10:00", "10:01"]):
                ledger.record(_ev("a" * 32, f"E{i}", f"2026-12-26T{t}:00+09:00"))
            rows = ledger.query(session_id="a" * 32, limit=2)
            self.assertEqual([r.label for r in rows], ["E1", "E2"])


class TestStrictTypes(unittest.TestCase):
    def test_watch_rejects_string_bool_and_float_int(self):
        with tempfile.TemporaryDirectory() as d:
            h = ApiHandlers(EventLedger(Path(d) / "e.db"))
            status, _ = asyncio.run(h.watch({"session": "a" * 32, "prompt": "x", "enabled": "false"}))
            self.assertEqual(status, 400)
            status, _ = asyncio.run(h.watch({"session": "a" * 32, "prompt": "x", "confirm": True}))
            self.assertEqual(status, 400)
            status, _ = asyncio.run(h.watch({"session": "a" * 32, "prompt": "x", "interval_sec": 5.5}))
            self.assertEqual(status, 400)

    def test_watch_rule_strict_int_and_bool(self):
        with self.assertRaises(ValueError):
            WatchRule(prompt="x", confirm=True)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            WatchRule(prompt="x", enabled="false")  # type: ignore[arg-type]


class TestPermissionGate(unittest.TestCase):
    async def _confirm(self, gate, prompt):
        return await gate.confirm("register_watch_rule", write=True, prompt=prompt)

    def test_deny_never_prompts(self):
        async def prompt(_):
            raise AssertionError("prompt must not be called in deny mode")
        self.assertFalse(asyncio.run(self._confirm(PermissionGate("deny"), prompt)))

    def test_ask_write_cancelled(self):
        async def prompt(_):
            return False
        self.assertFalse(asyncio.run(self._confirm(PermissionGate("ask"), prompt)))

    def test_tool_loop_blocks_denied_write_handler(self):
        reg = ToolRegistry()
        calls = []
        reg.register("write_tool", lambda args: calls.append(args) or "done",
                     description="w", write=True)

        async def model_fn(messages, tools):
            if any(m.get("role") == "tool" for m in messages):
                return {"role": "assistant", "content": "완료"}
            return {"role": "assistant", "content": None,
                    "tool_calls": [{"id": "1", "type": "function",
                                    "function": {"name": "write_tool", "arguments": "{}"}}]}

        out = asyncio.run(run_tool_loop(model_fn, reg, [{"role": "user", "content": "hi"}],
                                        gate=PermissionGate("deny")))
        self.assertEqual(calls, [])  # handler must not run
        self.assertEqual(out, "완료")


if __name__ == "__main__":
    unittest.main()