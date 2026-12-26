import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.bus import Bus
from vlm_agents_core.config import Config, load_config


class TestConfig(unittest.TestCase):
    def test_env_overrides(self):
        cfg = Config.from_env({"RADIANCE_URL": "http://127.0.0.1:8000/v1",
                               "VLM_AGENTS_MODEL": "muse-glimmer-1.5-30b-pi-agent"})
        self.assertEqual(cfg.url, "http://127.0.0.1:8000/v1")
        self.assertEqual(cfg.model, "muse-glimmer-1.5-30b-pi-agent")

    def test_toml_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "vlm-agents.toml"
            p.write_text('[server]\nurl = "http://127.0.0.1:9000/v1"\nmodel = "qwen4-35b-a3b"\n', encoding="utf-8")
            cfg = load_config(p, {})
            self.assertEqual(cfg.url, "http://127.0.0.1:9000/v1")
            self.assertEqual(cfg.model, "qwen4-35b-a3b")

    def test_env_beats_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "vlm-agents.toml"
            p.write_text('[server]\nurl = "http://127.0.0.1:9000/v1"\n', encoding="utf-8")
            cfg = load_config(p, {"RADIANCE_URL": "http://127.0.0.1:8000/v1"})
            self.assertEqual(cfg.url, "http://127.0.0.1:8000/v1")


class TestBus(unittest.TestCase):
    def test_publish_delivers_to_subscribers(self):
        bus = Bus()
        seen = []
        bus.subscribe("event", seen.append)
        bus.publish("event", {"label": "사람"})
        self.assertEqual(seen, [{"label": "사람"}])

    def test_unsubscribe(self):
        bus = Bus()
        seen = []
        bus.subscribe("event", seen.append)
        bus.unsubscribe("event", seen.append)
        bus.publish("event", 1)
        self.assertEqual(seen, [])


if __name__ == "__main__":
    unittest.main()