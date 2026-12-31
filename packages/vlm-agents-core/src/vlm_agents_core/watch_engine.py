"""Watch engine skeleton."""
class WatchEngine:
    def __init__(self):
        self.state = "idle"
    async def start(self): self.state = "watching"
    async def stop(self): self.state = "idle"