"""Client SDK for the Muse background service (OpenCode sdk analogue)."""
from __future__ import annotations

import httpx


class MuseClient:
    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.http = httpx.AsyncClient(transport=transport)

    async def status(self) -> dict:
        r = await self.http.get(self.base_url + "/api/status")
        r.raise_for_status()
        return r.json()

    async def get_rule(self) -> dict:
        r = await self.http.get(self.base_url + "/api/watch/rule")
        r.raise_for_status()
        return r.json()

    async def put_rule(self, rule: dict, expected_revision: int | None = None) -> dict:
        body = {"rule": rule}
        if expected_revision is not None:
            body["expected_revision"] = expected_revision
        r = await self.http.put(self.base_url + "/api/watch/rule", json=body)
        r.raise_for_status()
        return r.json()

    async def start_watch(self) -> dict:
        r = await self.http.post(self.base_url + "/api/watch/start", json={})
        r.raise_for_status()
        return r.json()

    async def stop_watch(self) -> dict:
        r = await self.http.post(self.base_url + "/api/watch/stop", json={})
        r.raise_for_status()
        return r.json()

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