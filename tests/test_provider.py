import unittest

from vlm_agents_core.provider import normalize_endpoint


class TestNormalizeEndpoint(unittest.TestCase):
    def test_appends_v1(self):
        self.assertEqual(normalize_endpoint("http://127.0.0.1:8000"), "http://127.0.0.1:8000/v1")

    def test_keeps_existing_v1_and_strips_trailing_slash(self):
        self.assertEqual(normalize_endpoint("http://127.0.0.1:8000/v1/"), "http://127.0.0.1:8000/v1")

    def test_rejects_userinfo_query_fragment(self):
        for bad in ["http://user:pw@host/v1", "http://host/v1?x=1", "http://host/v1#frag", "ftp://host/v1"]:
            with self.assertRaises(ValueError, msg=bad):
                normalize_endpoint(bad)

    def test_rejects_missing_host(self):
        with self.assertRaises(ValueError):
            normalize_endpoint("http:///v1")


if __name__ == "__main__":
    unittest.main()