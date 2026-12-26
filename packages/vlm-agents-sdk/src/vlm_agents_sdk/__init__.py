"""Client SDK for the Muse background service (OpenCode sdk analogue)."""
from __future__ import annotations

import httpx


class MuseClient:
    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.http = httpx.AsyncClient(transport=transport)

    async def events(self, session: str, **filters) -> list[dict]:
        allowed = {k: v for k, v in filters.items() if k in ("from", "to")}
        r = await self.http.post(self.base_url + "/api",
                                 json={"op": "events", "session": session, **allowed})
        r.raise_for_status()
        return r.json().get("events", [])

    async def watch(self, session: str, prompt: str, **kwargs) -> dict:
        allowed = {k: v for k, v in kwargs.items()
                   if k in ("interval_sec", "confirm", "cooldown_sec", "severity", "enabled", "webhook_url")}
        r = await self.http.post(self.base_url + "/api",
                                 json={"op": "watch", "session": session, "prompt": prompt, **allowed})
        r.raise_for_status()
        return r.json()