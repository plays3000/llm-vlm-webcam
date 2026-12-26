import os
import unittest

from vlm_agents_core.terminal_pty import TerminalPty


@unittest.skipUnless(os.name == "posix", "POSIX only")
class TestTerminalPty(unittest.IsolatedAsyncioTestCase):
    async def test_open_write_wait(self):
        pty = TerminalPty()
        await pty.open(80, 24)
        try:
            pty.write(b"echo pty-ok\nexit\n")
            code = await pty.wait()
            self.assertEqual(code, 0)
        finally:
            await pty.close()


if __name__ == "__main__":
    unittest.main()