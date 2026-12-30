import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.mcp import MCPServer
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.plugin import HookRegistry
from vlm_agents_core.skill import load_skill
from vlm_agents_schema import EventRecord


class TestMCP(unittest.TestCase):
    def _server(self):
        ledger = EventLedger(":memory:")
        sid = "a" * 32
        ledger.record(EventRecord(session_id=sid, label="사람", severity="info",
                                  reason="근거", detected_at="2026-12-26T10:00:00+09:00"))
        return MCPServer(ledger, session_id=sid)

    def test_tools_list(self):
        names = {t["name"] for t in self._server().handle("tools/list", {})["tools"]}
        self.assertIn("search_events", names)
        self.assertIn("get_timeline", names)
        self.assertIn("get_identity_history", names)

    def test_tools_call_search(self):
        result = self._server().handle("tools/call", {"name": "search_events",
                                                      "arguments": {"text": "사람"}})
        self.assertIn("사람", result["content"][0]["text"])

    def test_unknown_tool_error(self):
        from vlm_agents_core.mcp import MCPError
        with self.assertRaises(MCPError):
            self._server().handle("tools/call", {"name": "nope", "arguments": {}})

    def test_initialize(self):
        self.assertIn("protocolVersion", self._server().handle("initialize", {}))


class TestSkill(unittest.TestCase):
    def test_load_skill_frontmatter(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "SKILL.md"
            p.write_text("---\nname: watch-rule\ndescription: 감시 규칙 작성\n---\n# 본문\n", encoding="utf-8")
            skill = load_skill(p)
            self.assertEqual(skill.name, "watch-rule")
            self.assertEqual(skill.description, "감시 규칙 작성")
            self.assertIn("본문", skill.body)


class TestPluginHooks(unittest.TestCase):
    def test_before_tool_hook_runs(self):
        hooks = HookRegistry()
        seen = []
        hooks.on("before_tool", lambda name, args: seen.append(name))
        hooks.emit("before_tool", "search_events", {})
        self.assertEqual(seen, ["search_events"])


if __name__ == "__main__":
    unittest.main()