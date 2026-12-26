import asyncio
import unittest

from vlm_agents_core.permission import PermissionGate
from vlm_agents_core.tool import ToolRegistry, run_tool_loop


class TestRegistry(unittest.TestCase):
    def test_dispatch_and_unknown(self):
        reg = ToolRegistry()
        reg.register("echo", lambda args: args["text"], description="echo")
        self.assertEqual(asyncio.run(reg.call("echo", {"text": "hi"})), "hi")
        with self.assertRaises(KeyError):
            asyncio.run(reg.call("nope", {}))

    def test_definitions_shape(self):
        reg = ToolRegistry()
        reg.register("echo", lambda args: args, description="echo")
        defs = reg.definitions()
        self.assertEqual(defs[0]["type"], "function")
        self.assertEqual(defs[0]["function"]["name"], "echo")


class TestPermission(unittest.TestCase):
    def test_read_allowed_write_requires_approval(self):
        gate = PermissionGate(mode="ask")
        self.assertTrue(gate.check("search_events", write=False))
        self.assertFalse(gate.check("register_watch_rule", write=True))

    def test_allow_mode(self):
        gate = PermissionGate(mode="allow")
        self.assertTrue(gate.check("register_watch_rule", write=True))

    def test_deny_mode(self):
        gate = PermissionGate(mode="deny")
        self.assertFalse(gate.check("search_events", write=False))


class TestToolLoop(unittest.TestCase):
    def test_loop_executes_tool_and_returns_final(self):
        reg = ToolRegistry()
        reg.register("get_time", lambda args: "2026-12-26T10:00:00+09:00", description="time")

        async def fake_model(messages, tools):
            if any(m.get("role") == "tool" for m in messages):
                return {"role": "assistant", "content": "지금은 10시입니다."}
            return {"role": "assistant", "content": None,
                    "tool_calls": [{"id": "1", "type": "function",
                                    "function": {"name": "get_time", "arguments": "{}"}}]}

        result = asyncio.run(run_tool_loop(fake_model, reg, [{"role": "user", "content": "지금 몇 시?"}]))
        self.assertIn("10시", result)

    def test_loop_stops_when_no_tool_calls(self):
        reg = ToolRegistry()

        async def fake_model(messages, tools):
            return {"role": "assistant", "content": "답변입니다."}

        result = asyncio.run(run_tool_loop(fake_model, reg, [{"role": "user", "content": "hi"}]))
        self.assertEqual(result, "답변입니다.")


if __name__ == "__main__":
    unittest.main()