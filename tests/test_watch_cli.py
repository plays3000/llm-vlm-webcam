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
        # We cannot run real watch without server, so we only test argument parsing and
        # that the function returns a code without crashing for a valid args set.
        # The real JSONL header test requires a full integration; this is a smoke check.
        # Ensure parsing succeeds and does not raise.
        with patch("vlm_agents_cli.tui.load_config") as mock_load:
            cfg = MagicMock()
            cfg.home = Path("/tmp")
            cfg.api_key = ""
            cfg.reasoning_effort = "low"
            cfg.url = ""
            cfg.model = ""
            mock_load.return_value = cfg

            # Mock provider connect to fail fast with operational error
            with patch("vlm_agents_cli.tui.RadianceProvider") as MockProvider:
                mock_provider = MagicMock()
                mock_provider.connect = AsyncMock(side_effect=Exception("connect fail"))
                MockProvider.return_value = mock_provider

                code = await _run_watch_cli(["--prompt", "demo", "--json"])
                # Should be operational error -> 1
                self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()