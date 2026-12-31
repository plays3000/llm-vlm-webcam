import unittest
import asyncio
import tempfile
from unittest.mock import AsyncMock, patch

from vlm_agents_core.runtime import AgentRuntime
from vlm_agents_core.session import SessionStore
from vlm_agents_cli.app import App


class TestRuntime(unittest.IsolatedAsyncioTestCase):
    async def test_start_creates_camera_task_and_status_running(self):
        rt = AgentRuntime(camera_source="test")
        with patch.object(rt.camera, "start", new_callable=AsyncMock) as mock_start:
            with patch.object(rt.camera, "stop", new_callable=AsyncMock):
                await rt.start()
                self.assertEqual(rt.status, "running")
                self.assertIsNotNone(rt._camera_task)
                self.assertTrue(mock_start.called)
                await rt.shutdown()
                self.assertEqual(rt.status, "stopped")

    async def test_watch_lifecycle(self):
        rt = AgentRuntime(camera_source="test")
        with patch.object(rt.camera, "start", new_callable=AsyncMock):
            with patch.object(rt.camera, "stop", new_callable=AsyncMock):
                await rt.start()
                res = await rt.start_watch()
                self.assertIn("run_id", res)
                self.assertIsNotNone(rt.watch.run_id)
                self.assertEqual(rt.watch.state, "watching")
                self.assertEqual(rt.status, "running")
                await rt.stop_watch()
                self.assertEqual(rt.watch.state, "idle")
                self.assertIsNone(rt.watch.run_id)
                await rt.shutdown()
                self.assertEqual(rt.status, "stopped")

    async def test_watch_revision_increments_and_update_rule(self):
        rt = AgentRuntime(camera_source="test")
        with patch.object(rt.camera, "start", new_callable=AsyncMock):
            with patch.object(rt.camera, "stop", new_callable=AsyncMock):
                await rt.start()
                await rt.start_watch()
                rev_after_start = rt.watch.revision
                self.assertGreater(rev_after_start, 0)
                upd = await rt.update_rule({"prompt": "test"}, expected_revision=rev_after_start)
                self.assertEqual(upd["revision"], rev_after_start + 1)
                # revision mismatch should raise
                with self.assertRaises(ValueError):
                    await rt.update_rule({"prompt": "test"}, expected_revision=rev_after_start)
                await rt.shutdown()

    async def test_stop_watch_changes_state(self):
        rt = AgentRuntime(camera_source="test")
        with patch.object(rt.camera, "start", new_callable=AsyncMock):
            with patch.object(rt.camera, "stop", new_callable=AsyncMock):
                await rt.start()
                await rt.start_watch()
                self.assertEqual(rt.watch.state, "watching")
                await rt.stop_watch()
                self.assertEqual(rt.watch.state, "idle")
                self.assertEqual(rt.watch.run_id, None)
                await rt.shutdown()

    async def test_model_change_preserves_session(self):
        class MockProvider:
            def __init__(self):
                self.model = "m1"
                self.ids = ["m1", "m2"]
                self.url = "http://x"

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        tmp.close()
        try:
            sessions = SessionStore(tmp.name)
            provider = MockProvider()
            # out silences prints
            app = App(provider, sessions, ledger=object(), out=lambda *a, **k: None)
            old_sid = app.session_id
            sessions.append_message(old_sid, "user", "hello")
            # change model via command
            await app.command("/model m2")
            new_sid = app.session_id
            self.assertNotEqual(old_sid, new_sid)
            self.assertEqual(provider.model, "m2")
            # old session preserved
            old_msgs = sessions.load(old_sid)["messages"]
            self.assertEqual(len(old_msgs), 1)
            self.assertEqual(old_msgs[0]["content"], "hello")
            # new session is empty
            new_msgs = sessions.load(new_sid)["messages"]
            self.assertEqual(len(new_msgs), 0)
        finally:
            import os
            try:
                os.unlink(tmp.name)
            except Exception:
                pass

    async def test_model_same_selection_keeps_session(self):
        class MockProvider:
            def __init__(self):
                self.model = "m1"
                self.ids = ["m1", "m2"]
                self.url = "http://x"

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
        tmp.close()
        try:
            sessions = SessionStore(tmp.name)
            provider = MockProvider()
            app = App(provider, sessions, ledger=object(), out=lambda *a, **k: None)
            sid_before = app.session_id
            await app.command("/model m1")
            sid_after = app.session_id
            self.assertEqual(sid_before, sid_after)
            self.assertEqual(provider.model, "m1")
        finally:
            import os
            try:
                os.unlink(tmp.name)
            except Exception:
                pass


if __name__ == "__main__":
    unittest.main()