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

    def test_interval_30_confirm_3_fires_event_record(self):
        from vlm_agents_core.lamp_watch import LampWatcher
        from vlm_agents_core.memory import EventLedger
        from vlm_agents_schema import WatchRule
        with tempfile.TemporaryDirectory() as d:
            ledger = EventLedger(Path(d) / "e.db")
            rule = WatchRule(prompt="test", interval_sec=30, confirm=3, cooldown_sec=0)
            class FakeLampProvider:
                async def lamp_frame(self, req):
                    return None
                async def lamp_ask(self, req):
                    class R:
                        answer = '{"state":"yes","summary":"ok"}'
                    return R()
                async def lamp_end(self, session):
                    pass
            watcher = LampWatcher(FakeLampProvider(), ledger, rule, owner_session_id="a"*32)
            # three consecutive yes with monotonic times
            async def run():
                r1 = await watcher.check(monotonic_now=0.0)
                r2 = await watcher.check(monotonic_now=1.0)
                r3 = await watcher.check(monotonic_now=2.0)
                self.assertFalse(r1)
                self.assertFalse(r2)
                self.assertTrue(r3)
                events = ledger.query(session_id="a"*32)
                self.assertEqual(len(events), 1)
                ev = events[0]
                # detected_at must be a realistic timestamp, not epoch from monotonic
                self.assertTrue(ev.detected_at.startswith("202"))
                self.assertEqual(ev.label, "test")
            asyncio.run(run())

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