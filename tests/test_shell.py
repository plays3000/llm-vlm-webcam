import asyncio
import tempfile
import unittest
from pathlib import Path

from vlm_agents_core.shell import OutputPage, ShellManager, ShellRequest


class TestShellManager(unittest.IsolatedAsyncioTestCase):
    async def test_pwd_and_exit_code(self):
        mgr = ShellManager()
        try:
            with tempfile.TemporaryDirectory() as d:
                info = await mgr.start("s1", ShellRequest("pwd", Path(d)))
                await mgr.wait("s1", info.id)
                page = mgr.output("s1", info.id)
                self.assertEqual(info.exit_code, 0)
                self.assertIn(str(Path(d).resolve()), page.output)
                self.assertEqual(info.status, "exited")
        finally:
            await mgr.aclose()

    async def test_stderr_merged_and_exit_7(self):
        mgr = ShellManager()
        try:
            info = await mgr.start("s1", ShellRequest("echo err >&2; exit 7", Path.cwd()))
            await mgr.wait("s1", info.id)
            self.assertEqual(info.exit_code, 7)
            self.assertIn("err", mgr.output("s1", info.id).output)
        finally:
            await mgr.aclose()

    async def test_session_isolation(self):
        mgr = ShellManager()
        try:
            info = await mgr.start("s1", ShellRequest("true", Path.cwd()))
            await mgr.wait("s1", info.id)
            with self.assertRaises(KeyError):
                mgr.output("s2", info.id)
            with self.assertRaises(KeyError):
                await mgr.stop("s2", info.id)
        finally:
            await mgr.aclose()

    async def test_output_cursor_and_truncation(self):
        mgr = ShellManager()
        try:
            info = await mgr.start("s1", ShellRequest("printf '0123456789'", Path.cwd()))
            await mgr.wait("s1", info.id)
            first = mgr.output("s1", info.id, limit=4)
            self.assertEqual(first.output, "0123")
            self.assertTrue(first.truncated)
            second = mgr.output("s1", info.id, cursor=first.cursor, limit=4)
            self.assertEqual(second.output, "4567")
        finally:
            await mgr.aclose()

    async def test_timeout_background_transition(self):
        mgr = ShellManager()
        try:
            info = await mgr.start("s1", ShellRequest("sleep 5", Path.cwd(), timeout=100))
            info = await mgr.wait("s1", info.id)
            self.assertEqual(info.status, "timeout")
        finally:
            await mgr.aclose()

    async def test_stop_kills(self):
        mgr = ShellManager()
        try:
            info = await mgr.start("s1", ShellRequest("sleep 30", Path.cwd(), background=True))
            stopped = await mgr.stop("s1", info.id)
            self.assertEqual(stopped.status, "killed")
        finally:
            await mgr.aclose()


if __name__ == "__main__":
    unittest.main()