import asyncio
import unittest

import httpx

from vlm_agents_core.memory import EventLedger
from vlm_agents_server.handlers import ApiHandlers
from vlm_agents_sdk import MuseClient
from vlm_agents_schema import WatchRule


class TestHandlers(unittest.TestCase):
    def setUp(self):
        self.ledger = EventLedger(":memory:")
        self.handlers = ApiHandlers(self.ledger)

    def test_watch_register_and_events(self):
        status, body = asyncio.run(self.handlers.watch(
            {"session": "a" * 32, "prompt": "사람이 들어왔는가"}))
        self.assertEqual(status, 200)
        self.assertEqual(body["rule"]["prompt"], "사람이 들어왔는가")
        status, body = asyncio.run(self.handlers.events({"session": "a" * 32}))
        self.assertEqual(status, 200)
        self.assertEqual(body["events"], [])

    def test_watch_validation_error(self):
        status, body = asyncio.run(self.handlers.watch({"session": "bad", "prompt": "x"}))
        self.assertEqual(status, 400)
        self.assertIn("error", body)

    def test_snapshot_stores_only_timestamp_and_text(self):
        status, body = asyncio.run(self.handlers.snapshot(
            {"session": "a" * 32, "jpeg": "eA=="}))
        self.assertEqual(status, 200)
        self.assertIn("received_at", body)
        self.assertNotIn("jpeg", body)


class TestSDK(unittest.TestCase):
    def test_client_calls_handlers_via_transport(self):
        async def fake_transport(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"events": []})

        client = MuseClient("http://127.0.0.1:8767", transport=httpx.MockTransport(fake_transport))
        self.assertEqual(asyncio.run(client.events("a" * 32)), [])


if __name__ == "__main__":
    unittest.main()