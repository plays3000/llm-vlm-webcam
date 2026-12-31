"""Watch engine skeleton."""
import uuid
import asyncio

class WatchEngine:
    def __init__(self):
        self.state = "idle"
        self.run_id = None
        self.revision = 0
        self._watching = False
        self._reconnect_attempts = 0

    async def start(self, rule=None):
        if self._watching:
            return self.run_id
        self.run_id = str(uuid.uuid4())
        self.revision += 1
        self.state = "starting"
        # simulate prepare
        await asyncio.sleep(0)
        self.state = "watching"
        self._watching = True
        self._reconnect_attempts = 0
        return self.run_id

    async def stop(self):
        self.state = "idle"
        self._watching = False
        self.run_id = None

    async def update_rule(self, rule, expected_revision):
        if expected_revision != self.revision:
            raise ValueError("revision mismatch")
        self.revision += 1
        return self.revision

    async def handle_disconnect(self, recoverable=True):
        if not self._watching:
            return
        if recoverable:
            self.state = "recovering"
            # exponential backoff capped at 15s
            backoff = min(15, 1 * (2 ** self._reconnect_attempts))
            await asyncio.sleep(0)  # placeholder
            self._reconnect_attempts += 1
            self.state = "watching"
        else:
            self.state = "error"
            self._watching = False