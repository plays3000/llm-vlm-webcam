import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.config import load_config
from vlm_agents_core.provider import RadianceProvider


class FakeHTTP:
    def __init__(self, payload):
        self.payload = payload
        self.requests = []

    async def get(self, url, **kw):
        self.requests.append((url, kw.get("headers", {})))
        return _Resp(self.payload)


class _Resp:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return self

    def json(self):
        return self._payload


class TestConfigPrecedence(unittest.TestCase):
    def test_partial_toml_keeps_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "vlm-agents.toml"
            p.write_text('[notify]\nntfy_url = "https://example.invalid/x"\n', encoding="utf-8")
            cfg = load_config(p, {})
            self.assertEqual(cfg.url, "http://127.0.0.1:8000/v1")
            self.assertEqual(cfg.ntfy_url, "https://example.invalid/x")

    def test_env_beats_file_field_by_field(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "vlm-agents.toml"
            p.write_text('[server]\nurl = "http://file.invalid/v1"\nmodel = "file-model"\n', encoding="utf-8")
            cfg = load_config(p, {"RADIANCE_URL": "http://env.invalid/v1"})
            self.assertEqual(cfg.url, "http://env.invalid/v1")
            self.assertEqual(cfg.model, "file-model")


class TestConnect(unittest.TestCase):
    def test_explicit_missing_model_not_replaced(self):
        http = FakeHTTP({"data": [{"id": "muse-glimmer-1.5-30b-pi-agent"}]})
        provider = RadianceProvider(http, api_key="")
        with self.assertRaisesRegex(ValueError, "no-such-model"):
            asyncio.run(provider.connect("http://127.0.0.1:8000/v1", model="no-such-model"))

    def test_unique_glimmer_candidate_selected(self):
        http = FakeHTTP({"data": [{"id": "other"}, {"id": "muse-glimmer-1.5-30b-pi-agent"}]})
        provider = RadianceProvider(http, api_key="")
        asyncio.run(provider.connect("http://127.0.0.1:8000/v1"))
        self.assertEqual(provider.model, "muse-glimmer-1.5-30b-pi-agent")

    def test_key_not_sent_to_untrusted_destination(self):
        http = FakeHTTP({"data": [{"id": "m"}]})
        provider = RadianceProvider(http, api_key="secret")
        with self.assertRaisesRegex(ValueError, "신뢰"):
            asyncio.run(provider.connect("http://evil.invalid/v1"))
        self.assertEqual(http.requests, [])


if __name__ == "__main__":
    unittest.main()