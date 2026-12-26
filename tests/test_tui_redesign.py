import unittest

from vlm_agents_cli.state import should_show_sidebar
from vlm_agents_cli.widgets.chat_view import ChatView


class TestSidebarVisibility(unittest.TestCase):
    def test_hidden_below_120_by_default(self):
        self.assertFalse(should_show_sidebar(80, explicit=None))
        self.assertFalse(should_show_sidebar(119, explicit=None))

    def test_shown_at_120_and_wider(self):
        self.assertTrue(should_show_sidebar(120, explicit=None))
        self.assertTrue(should_show_sidebar(160, explicit=None))

    def test_explicit_toggle_wins(self):
        self.assertTrue(should_show_sidebar(80, explicit=True))
        self.assertFalse(should_show_sidebar(160, explicit=False))


class TestChatViewCoalescing(unittest.TestCase):
    def test_stream_chunks_coalesce_until_flush(self):
        view = ChatView()
        written = []
        view.write = written.append  # type: ignore[method-assign]
        view.stream_chunk("안녕")
        view.stream_chunk("하세요.")
        self.assertEqual(written, [])
        view.flush()
        self.assertEqual(len(written), 1)
        self.assertIn("안녕하세요.", written[0])

    def test_flush_without_pending_is_noop(self):
        view = ChatView()
        written = []
        view.write = written.append  # type: ignore[method-assign]
        view.flush()
        self.assertEqual(written, [])


if __name__ == "__main__":
    unittest.main()