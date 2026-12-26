"""SQLite-backed chat sessions (OpenCode session.ts analogue)."""
from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any


class SessionStore:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, created_at TEXT NOT NULL, model TEXT DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL
            );
            """
        )
        self.db.commit()

    def create(self, model: str = "") -> str:
        sid = uuid.uuid4().hex
        from datetime import datetime, timezone
        self.db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                        (sid, datetime.now(timezone.utc).isoformat(), model))
        self.db.commit()
        return sid

    def append_message(self, session_id: str, role: str, content: Any) -> None:
        self.db.execute("INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                        (session_id, role, json.dumps(content, ensure_ascii=False)
                         if not isinstance(content, str) else content))
        self.db.commit()

    def load(self, session_id: str) -> dict[str, Any]:
        row = self.db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise KeyError(session_id)
        rows = self.db.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
            (session_id,)).fetchall()
        messages = []
        for r in rows:
            try:
                content = json.loads(r["content"])
            except (json.JSONDecodeError, TypeError):
                content = r["content"]
            messages.append({"role": r["role"], "content": content})
        return {"id": row["id"], "created_at": row["created_at"], "model": row["model"],
                "messages": messages}

    def list(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute("SELECT * FROM sessions ORDER BY created_at")]

    def clear(self, session_id: str) -> None:
        self.db.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        self.db.commit()