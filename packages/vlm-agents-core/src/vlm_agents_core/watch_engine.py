"""Watch engine skeleton."""
import uuid

class WatchEngine:
    def __init__(self):
        self.state = "idle"
        self.run_id = None
        self.revision = 0
        self._watching = False

    async def start(self, rule=None):
        if self._watching:
            # return existing run_id
            return self.run_id
        self.run_id = str(uuid.uuid4())
        self.revision += 1
        self.state = "watching"
        self._watching = True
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