import unittest

from vlm_agents_core.snapshot import FrameBuffer, motion_diff
from vlm_agents_core.watch import WatchStateMachine
from vlm_agents_schema import Verdict, WatchRule


class TestFrameBuffer(unittest.TestCase):
    def test_keeps_only_last_n(self):
        buf = FrameBuffer(maxlen=3)
        for i in range(5):
            buf.append(i)
        self.assertEqual(list(buf), [2, 3, 4])

    def test_recent(self):
        buf = FrameBuffer(maxlen=10)
        buf.extend([1, 2, 3, 4])
        self.assertEqual(buf.recent(2), [3, 4])


class TestMotionDiff(unittest.TestCase):
    def test_identical_is_zero(self):
        self.assertEqual(motion_diff(b"\x80" * 12, b"\x80" * 12), 0.0)

    def test_different_is_positive(self):
        self.assertGreater(motion_diff(b"\x00" * 12, b"\xff" * 12), 0.9)


class TestWatchStateMachine(unittest.TestCase):
    def _machine(self, **kw):
        rule = WatchRule(prompt="사람이 들어왔는가", **kw)
        return WatchStateMachine(rule)

    def test_fires_after_confirm_consecutive_yes(self):
        m = self._machine(confirm=2, cooldown_sec=0)
        self.assertFalse(m.observe(Verdict("yes", "사람"), now=0.0))
        self.assertTrue(m.observe(Verdict("yes", "사람"), now=1.0))

    def test_no_resets_counter(self):
        m = self._machine(confirm=2, cooldown_sec=0)
        m.observe(Verdict("yes", "사람"), now=0.0)
        m.observe(Verdict("no", "없음"), now=1.0)
        self.assertFalse(m.observe(Verdict("yes", "사람"), now=2.0))

    def test_cooldown_blocks_refire(self):
        m = self._machine(confirm=1, cooldown_sec=30)
        self.assertTrue(m.observe(Verdict("yes", "사람"), now=0.0))
        self.assertFalse(m.observe(Verdict("yes", "사람"), now=10.0))
        # A new episode (two negatives in between) may fire again after cooldown.
        m.observe(Verdict("no", "없음"), now=20.0)
        m.observe(Verdict("no", "없음"), now=21.0)
        self.assertTrue(m.observe(Verdict("yes", "사람"), now=31.0))

    def test_unknown_does_not_count(self):
        m = self._machine(confirm=1, cooldown_sec=0)
        self.assertFalse(m.observe(Verdict("unknown", "판단 불가"), now=0.0))


if __name__ == "__main__":
    unittest.main()