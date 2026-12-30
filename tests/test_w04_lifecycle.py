import asyncio
import os
import tempfile
import unittest
from pathlib import Path

from vlm_agents_cli.app import App
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore


class FakeProvider:
    url = "http://127.0.0.1:8000/v1"
    model = "muse-glimmer-1.5-30b-pi-agent"
    ids = ["muse-glimmer-1.5-30b-pi-agent"]
    lamp = True
    fps = 2


class TestLifecycle(unittest.TestCase):
    def _app(self, tmp):
        return App(FakeProvider(), SessionStore(Path(tmp) / "s.db"),
                   EventLedger(Path(tmp) / "e.db"), out=lambda *a, **k: None)

    def test_double_start_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            app = self._app(d)
            from vlm_agents_schema import WatchRule
            app.set_rule(WatchRule(prompt="x"))
            os.environ["VLM_AGENTS_CAMERA"] = "/tmp/nonexistent.mp4"
            async def run():
                app.job = asyncio.create_task(asyncio.sleep(60))
                with self.assertRaises(ValueError):
                    await app.start_watch()
            asyncio.run(run())
            app.job.cancel()

    def test_double_stop_safe(self):
        with tempfile.TemporaryDirectory() as d:
            app = self._app(d)
            asyncio.run(app.stop())
            asyncio.run(app.stop())
            self.assertEqual(app.state, "중지")

    def test_stale_callback_does_not_clear_new_job(self):
        with tempfile.TemporaryDirectory() as d:
            app = self._app(d)
            async def run():
                old = asyncio.create_task(asyncio.sleep(60))
                new = asyncio.create_task(asyncio.sleep(60))
                app.job = new
                app._watch_done(old)
                self.assertIs(app.job, new)
                old.cancel(); new.cancel()
                await asyncio.gather(old, new, return_exceptions=True)
            asyncio.run(run())


if __name__ == "__main__":
    unittest.main()