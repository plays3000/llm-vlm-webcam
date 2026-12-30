import json
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from vlm_agents_cli.tui import _run_watch_cli
from vlm_agents_schema import WatchRule


class TestWatchCli(unittest.IsolatedAsyncioTestCase):
    async def test_exit_code_usage(self):
        # missing required --prompt
        code = await _run_watch_cli([])
        self.assertEqual(code, 2)

    async def test_exit_code_invalid_interval(self):
        # interval out of range -> WatchRule validation fails
        code = await _run_watch_cli(["--prompt", "test", "--interval", "1"])
        self.assertEqual(code, 2)

    async def test_jsonl_header_fields(self):
        # Validate JSONL header fields and event.recorded shape with mocked execution
        import asyncio
        import io
        with patch("vlm_agents_cli.tui.load_config") as mock_load:
            cfg = MagicMock()
            cfg.home = Path("/tmp")
            cfg.api_key = ""
            cfg.reasoning_effort = "low"
            cfg.url = "http://127.0.0.1:8000/v1"
            cfg.model = "test-model"
            mock_load.return_value = cfg

            with patch("vlm_agents_cli.tui.RadianceProvider") as MockProvider:
                mock_provider = MagicMock()
                mock_provider.connect = AsyncMock()
                MockProvider.return_value = mock_provider

                with patch("vlm_agents_cli.tui.App") as MockApp:
                    mock_app = MagicMock()
                    mock_app.session_id = "0123456789abcdef0123456789abcdef"
                    mock_app.set_rule = MagicMock()
                    mock_app.start_watch = AsyncMock()
                    mock_app.stop = AsyncMock()
                    fut = asyncio.get_event_loop().create_future()
                    fut.set_result(None)
                    mock_app.job = fut
                    MockApp.return_value = mock_app

                    captured = io.StringIO()
                    old_stdout = sys.stdout
                    sys.stdout = captured
                    try:
                        code = await _run_watch_cli(["--prompt", "demo", "--json"])
                    finally:
                        sys.stdout = old_stdout

                    self.assertEqual(code, 0)
                    output = captured.getvalue()
                    lines = [json.loads(l) for l in output.strip().splitlines() if l.strip()]
                    # Validate watch.started
                    started = [l for l in lines if l.get("type") == "watch.started"]
                    self.assertTrue(started, "watch.started not emitted")
                    for obj in started:
                        self.assertEqual(obj.get("v"), 1)
                        self.assertEqual(obj.get("type"), "watch.started")
                        self.assertIn("at", obj)
                        self.assertIn("run_id", obj)
                        self.assertIn("session_id", obj)
                        self.assertTrue(obj["run_id"].startswith("run-"))
                        self.assertEqual(len(obj["session_id"]), 32)
                        # Empty key field must be omitted, not sent as empty string
                        for k, v in obj.items():
                            if isinstance(v, str):
                                self.assertNotEqual(v, "", f"Empty string for key {k}")

                    # Validate watch.stopped
                    stopped = [l for l in lines if l.get("type") == "watch.stopped"]
                    self.assertTrue(stopped, "watch.stopped not emitted")
                    for obj in stopped:
                        self.assertEqual(obj.get("v"), 1)
                        self.assertIn("run_id", obj)
                        self.assertIn("session_id", obj)

                    # Validate event.recorded shape if present
                    for l in lines:
                        if l.get("type") == "event.recorded":
                            self.assertEqual(l.get("v"), 1)
                            self.assertIn("event_id", l)
                            self.assertIn("label", l)
                            self.assertIn("reason", l)
                            self.assertIn("severity", l)
                            self.assertIn("source", l)
                            self.assertIn("run_id", l)
                            self.assertIn("session_id", l)
                            # No empty string fields
                            for k, v in l.items():
                                if isinstance(v, str):
                                    self.assertNotEqual(v, "", f"Empty string for key {k} in event.recorded")


if __name__ == "__main__":
    unittest.main()