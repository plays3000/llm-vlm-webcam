import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_core.config import Config, load_config
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.provider import RadianceProvider
from vlm_agents_core.session import SessionStore
from vlm_agents_protocol import ChatRequest


class TestConfigReasoning(unittest.TestCase):
    def test_env_and_toml(self):
        cfg = Config.from_env({"VLM_AGENTS_REASONING_EFFORT": "high"})
        self.assertEqual(cfg.reasoning_effort, "high")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "vlm-agents.toml"
            p.write_text('[server]\nreasoning_effort = "medium"\n', encoding="utf-8")
            self.assertEqual(load_config(p, {}).reasoning_effort, "medium")


class TestProviderReasoning(unittest.TestCase):
    def test_chat_includes_reasoning_effort(self):
        seen = {}

        class FakeHTTP:
            class _Stream:
                async def __aenter__(self_inner):
                    return self_inner

                async def __aexit__(self_inner, *a):
                    return False

                headers = {"content-type": "application/json"}

                def raise_for_status(self_inner):
                    return None

                async def aread(self_inner):
                    import json
                    return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode()

            def stream(self, method, url, **kw):
                seen.update(kw.get("json", {}))
                return self._Stream()

        provider = RadianceProvider(FakeHTTP(), api_key="")
        provider.url = "http://127.0.0.1:8000/v1"
        provider.model = "muse-glimmer-1.5-30b-pi-agent"
        asyncio.run(provider.chat(ChatRequest(model=provider.model, messages=[], reasoning_effort="high")))
        self.assertEqual(seen["reasoning_effort"], "high")


class TestThinkingCommand(unittest.TestCase):
    def test_thinking_command_and_local_alias(self):
        class FakeProvider:
            url = ""
            model = ""
            ids = ["muse-glimmer-1.5-30b-pi-agent"]
            lamp = True
            fps = 2

            async def connect(self, url, model=""):
                self.url = url
                self.model = "muse-glimmer-1.5-30b-pi-agent"
                return []

        with tempfile.TemporaryDirectory() as d:
            app = App(FakeProvider(), SessionStore(Path(d) / "s.db"),
                      EventLedger(Path(d) / "e.db"), out=lambda *a, **k: None)
            asyncio.run(app.command("/thinking high"))
            self.assertEqual(app.reasoning_effort, "high")
            asyncio.run(app.command("/connect local"))
            self.assertEqual(app.provider.url, "http://127.0.0.1:8000/v1")


if __name__ == "__main__":
    unittest.main()