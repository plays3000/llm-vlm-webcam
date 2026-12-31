"""Minimal HTTP server skeleton."""
class HttpServer:
    def __init__(self, host="127.0.0.1", port=8767):
        self.host = host
        self.port = port
    async def start(self): pass
    async def stop(self): pass