"""In-memory last-receipt timestamps per session. JPEGs are never stored."""
from __future__ import annotations


class SnapshotStore:
    def __init__(self) -> None:
        self._last: dict[str, str] = {}

    def put(self, session: str, received_at: str) -> None:
        self._last[session] = received_at

    def last(self, session: str) -> str | None:
        return self._last.get(session)