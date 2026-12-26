import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

from vlm_agents_core.memory import EventLedger
from vlm_agents_server.handlers import ApiHandlers
from vlm_agents_server.http_server import make_handler


class TestHttpTransport(unittest.TestCase):
    def setUp(self):
        self.ledger = EventLedger(":memory:")
        handler = make_handler(ApiHandlers(self.ledger))
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def _post(self, path, body):
        req = urllib.request.Request(
            self.base + path, data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_health(self):
        with urllib.request.urlopen(self.base + "/health", timeout=5) as r:
            self.assertEqual(json.loads(r.read())["status"], "ok")

    def test_watch_events_snapshot_roundtrip(self):
        status, body = self._post("/api", {"op": "watch", "session": "a" * 32,
                                           "prompt": "사람이 들어왔는가"})
        self.assertEqual(status, 200)
        self.assertEqual(body["rule"]["prompt"], "사람이 들어왔는가")
        status, body = self._post("/api", {"op": "events", "session": "a" * 32})
        self.assertEqual(status, 200)
        self.assertEqual(body["events"], [])
        status, body = self._post("/api", {"op": "snapshot", "session": "a" * 32, "jpeg": "eA=="})
        self.assertEqual(status, 200)
        self.assertIn("received_at", body)
        self.assertNotIn("jpeg", body)

    def test_invalid_session_400_and_unknown_op_404(self):
        status, _ = self._post("/api", {"op": "watch", "session": "bad", "prompt": "x"})
        self.assertEqual(status, 400)
        status, _ = self._post("/api", {"op": "nope", "session": "a" * 32})
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()