import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_core.config import find_config, load_config
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore


class FakeProvider:
    url = ""
    model = ""
    ids = []
    lamp = True
    fps = 2


class TestConfigDiscovery(unittest.TestCase):
    def test_finds_config_in_parent(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "vlm-agents.toml").write_text('[server]\nurl = "http://127.0.0.1:8000/v1"\n', encoding="utf-8")
            deep = root / "a" / "b"
            deep.mkdir(parents=True)
            self.assertEqual(find_config(deep), root / "vlm-agents.toml")

    def test_api_key_file_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            key = Path(d) / "keyfile"
            key.write_text("secret-key\n", encoding="utf-8")
            cfg = load_config(None, {"RADIANCE_API_KEY_FILE": str(key)})
            self.assertEqual(cfg.api_key, "secret-key")

    def test_env_key_beats_file(self):
        with tempfile.TemporaryDirectory() as d:
            key = Path(d) / "keyfile"
            key.write_text("file-key\n", encoding="utf-8")
            cfg = load_config(None, {"RADIANCE_API_KEY": "env-key", "RADIANCE_API_KEY_FILE": str(key)})
            self.assertEqual(cfg.api_key, "env-key")


class TestNoticeCallback(unittest.TestCase):
    def test_command_output_goes_to_notice(self):
        with tempfile.TemporaryDirectory() as d:
            notices = []
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None,
                      on_notice=notices.append)
            import asyncio
            asyncio.run(app.command("/status"))
            self.assertTrue(any("감시" in n for n in notices))


if __name__ == "__main__":
    unittest.main()