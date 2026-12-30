import asyncio
import unittest
from vlm_agents_core.tool import ToolRegistry
from vlm_agents_core.permission import PermissionGate
from vlm_agents_cli.dialogs.shell_permission_dialog import ShellPermissionDialog


class TestGateBypass(unittest.TestCase):
    def test_write_without_gate_is_denied(self):
        reg = ToolRegistry()
        called = []
        reg.register("write_tool", lambda args: called.append(args) or "ok", description="w", write=True)
        # No gate set -> writes must be denied
        with self.assertRaises(PermissionError):
            asyncio.run(reg.call("write_tool", {}))
        self.assertEqual(called, [])

    def test_write_with_allow_gate_executes(self):
        reg = ToolRegistry(gate=PermissionGate("allow"))
        called = []
        reg.register("write_tool", lambda args: called.append(args) or "ok", description="w", write=True)
        result = asyncio.run(reg.call("write_tool", {"x": 1}))
        self.assertEqual(result, "ok")
        self.assertEqual(called, [{"x": 1}])


class TestArgumentValidation(unittest.TestCase):
    def test_broken_json_arguments_do_not_execute(self):
        # Simulate run_tool_loop behavior with broken JSON
        reg = ToolRegistry()
        called = []
        reg.register("echo", lambda args: called.append(args) or "ok", description="echo")
        # Direct call with invalid args should be validated
        # For now we test that ToolRegistry.call validates args against schema
        # If schema requires 'text' property, missing should raise
        reg.register("needs_text", lambda args: called.append(args) or "ok",
                     description="needs text",
                     parameters={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"], "additionalProperties": False},
                     write=False)
        with self.assertRaises(ValueError):
            asyncio.run(reg.call("needs_text", {}))
        self.assertEqual(called, [])


class TestPermissionConfirmExplicitTrue(unittest.TestCase):
    def test_confirm_requires_explicit_true(self):
        async def prompt_no_string(_):
            return "no"  # truthy string, should not be approved

        async def prompt_yes_string(_):
            return "yes"

        async def prompt_true(_):
            return True

        async def prompt_false(_):
            return False

        gate = PermissionGate("ask")

        # "no" string must be denied
        result = asyncio.run(gate.confirm("tool", write=True, prompt=prompt_no_string))
        self.assertFalse(result, "String 'no' should not be treated as approval")

        # "yes" string must be denied (only True allowed)
        result = asyncio.run(gate.confirm("tool", write=True, prompt=prompt_yes_string))
        self.assertFalse(result, "String 'yes' should not be treated as approval")

        # explicit True allowed
        result = asyncio.run(gate.confirm("tool", write=True, prompt=prompt_true))
        self.assertTrue(result)

        # explicit False denied
        result = asyncio.run(gate.confirm("tool", write=True, prompt=prompt_false))
        self.assertFalse(result)


class TestShellDialogDefaultFocus(unittest.TestCase):
    def test_default_focus_is_deny(self):
        # ShellPermissionDialog should have AUTO_FOCUS pointing to deny button
        # Check class attribute
        self.assertTrue(hasattr(ShellPermissionDialog, "AUTO_FOCUS"))
        # Expect selector for deny button
        # The deny button has id="deny"
        focus = ShellPermissionDialog.AUTO_FOCUS
        # Accept "#deny" or "Button#deny"
        self.assertIsNotNone(focus)
        self.assertIn("deny", focus)


if __name__ == "__main__":
    unittest.main()