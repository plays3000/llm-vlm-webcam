"""Event ledger: timestamp-and-text only. No image/jpeg/snapshot columns, ever."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from vlm_agents_schema import EventRecord


class EventLedger:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL, label TEXT NOT NULL,
                severity TEXT NOT NULL, reason TEXT NOT NULL,
                detected_at TEXT NOT NULL,
                estimated_start_at TEXT, last_seen_at TEXT,
                source TEXT NOT NULL DEFAULT 'chat'
            );
            CREATE INDEX IF NOT EXISTS idx_events_detected ON events(detected_at);
            CREATE INDEX IF NOT EXISTS idx_events_label ON events(label);
            CREATE INDEX IF NOT EXISTS idx_events_session ON events(session_id, detected_at, id);
            """
        )
        self.db.commit()

    def count(self, session_id: str) -> int:
        row = self.db.execute(
            "SELECT COUNT(*) AS c FROM events WHERE session_id = ?", (session_id,)).fetchone()
        return int(row["c"] or 0)

    def columns(self) -> list[str]:
        return [r[1] for r in self.db.execute("PRAGMA table_info(events)")]

    def record(self, event: EventRecord) -> int:
        cur = self.db.execute(
            "INSERT INTO events (session_id, label, severity, reason, detected_at,"
            " estimated_start_at, last_seen_at, source) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (event.session_id, event.label, event.severity, event.reason,
             event.detected_at, event.estimated_start_at, event.last_seen_at, event.source))
        self.db.commit()
        return int(cur.lastrowid)

    def _to_record(self, row: sqlite3.Row) -> EventRecord:
        return EventRecord(
            id=row["id"], session_id=row["session_id"], label=row["label"],
            severity=row["severity"], reason=row["reason"],
            detected_at=row["detected_at"],
            estimated_start_at=row["estimated_start_at"],
            last_seen_at=row["last_seen_at"], source=row["source"])

    def query(self, from_: str | None = None, to: str | None = None,
              *, session_id: str | None = None, limit: int | None = None) -> list[EventRecord]:
        sql = "SELECT * FROM events WHERE 1=1"
        args: list[str] = []
        if from_:
            sql += " AND detected_at >= ?"; args.append(from_)
        if to:
            sql += " AND detected_at <= ?"; args.append(to)
        if session_id:
            sql += " AND session_id = ?"; args.append(session_id)
        sql += " ORDER BY detected_at DESC, id DESC"
        if limit is not None:
            sql += " LIMIT ?"; args.append(int(limit))
        rows = [self._to_record(r) for r in self.db.execute(sql, args)]
        rows.reverse()  # display order: oldest first
        return rows

    def search(self, text: str, *, session_id: str | None = None,
               limit: int = 20) -> list[EventRecord]:
        sql = "SELECT * FROM events WHERE (label LIKE ? OR reason LIKE ?)"
        args: list = [f"%{text}%", f"%{text}%"]
        if session_id:
            sql += " AND session_id = ?"; args.append(session_id)
        sql += " ORDER BY detected_at DESC, id DESC LIMIT ?"
        args.append(int(limit))
        rows = [self._to_record(r) for r in self.db.execute(sql, args)]
        rows.reverse()
        return rows

    def first_last(self, label: str, *, session_id: str | None = None) -> tuple[str | None, str | None, int]:
        sql = "SELECT MIN(detected_at) AS f, MAX(detected_at) AS l, COUNT(*) AS c FROM events WHERE label = ?"
        args: list = [label]
        if session_id:
            sql += " AND session_id = ?"; args.append(session_id)
        row = self.db.execute(sql, args).fetchone()
        return row["f"], row["l"], int(row["c"] or 0)