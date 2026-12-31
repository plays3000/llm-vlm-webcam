"""Watch engine skeleton."""
import uuid
import asyncio

class WatchEngine:
    VALID_STATES = {"idle","starting","watching","analyzing","recovering","error"}

    def __init__(self):
        self.state = "idle"
        self.run_id = None
        self.revision = 0
        self.rule = None
        self._watching = False
        self._reconnect_attempts = 0

    async def start(self, rule=None):
        if self._watching:
            return self.run_id
        self.run_id = str(uuid.uuid4())
        if rule is not None:
            self.rule = rule
        self.revision += 1
        self.state = "starting"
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
        self.rule = rule
        self.revision += 1
        return self.revision

    async def set_analyzing(self):
        if self._watching:
            self.state = "analyzing"

    async def handle_disconnect(self, recoverable=True):
        if not self._watching:
            return
        if recoverable:
            self.state = "recovering"
            backoff = min(15, 1 * (2 ** self._reconnect_attempts))
            await asyncio.sleep(0)
            self._reconnect_attempts += 1
            self.state = "watching"
        else:
            self.state = "error"
            self._watching = False

    def is_valid_state(self):
        return self.state in self.VALID_STATES