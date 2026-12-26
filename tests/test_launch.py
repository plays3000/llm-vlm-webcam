import unittest

from vlm_agents_cli.tui import _build_app


class TestBuildApp(unittest.TestCase):
    def test_returns_app_http_and_config(self):
        app, http, cfg = _build_app()
        self.assertTrue(hasattr(app, "command"))
        self.assertTrue(hasattr(http, "get"))
        self.assertTrue(hasattr(cfg, "url"))


if __name__ == "__main__":
    unittest.main()