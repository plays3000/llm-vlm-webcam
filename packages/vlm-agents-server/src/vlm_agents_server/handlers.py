"""Local-only API handlers: watch registration, events, snapshot timestamps.

Snapshots store only the server receipt timestamp and text metadata.
The JPEG itself is never persisted (timestamp-and-text policy).
"""
from __future__ import annotations

from datetime import datetime, timezone

from vlm_agents_core.memory import EventLedger
from vlm_agents_schema import WatchRule

from .snapshots import SnapshotStore


class ApiHandlers:
    def __init__(self, ledger: EventLedger, snapshots: SnapshotStore | None = None) -> None:
        self.ledger = ledger
        self.snapshots = snapshots or SnapshotStore()
        self.rules: dict[str, WatchRule] = {}

    @staticmethod
    def _session(body: dict) -> str | None:
        session = body.get("session", "")
        if not isinstance(session, str) or len(session) != 32 or any(c not in "0123456789abcdef" for c in session):
            return None
        return session

    async def watch(self, body: dict) -> tuple[int, dict]:
        session = self._session(body)
        if session is None:
            return 400, {"error": "invalid session"}
        try:
            rule = WatchRule(
                prompt=body.get("prompt", ""),
                interval_sec=int(body.get("interval_sec", 5)),
                confirm=int(body.get("confirm", 2)),
                cooldown_sec=int(body.get("cooldown_sec", 60)),
                severity=body.get("severity", "info"),
                enabled=bool(body.get("enabled", True)),
                id=session,
            )
        except (ValueError, TypeError) as exc:
            return 400, {"error": str(exc)}
        self.rules[session] = rule
        return 200, {"rule": rule.to_dict()}

    async def events(self, body: dict) -> tuple[int, dict]:
        session = self._session(body)
        if session is None:
            return 400, {"error": "invalid session"}
        rows = self.ledger.query(body.get("from"), body.get("to"))
        return 200, {"events": [r.to_dict() for r in rows]}

    async def snapshot(self, body: dict) -> tuple[int, dict]:
        session = self._session(body)
        if session is None or not body.get("jpeg"):
            return 400, {"error": "invalid snapshot"}
        received_at = datetime.now(timezone.utc).isoformat()
        self.snapshots.put(session, received_at)
        return 200, {"received_at": received_at}