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
            CREATE INDEX IF NOT EXISTS idx_messages_session_id_id
            ON messages(session_id, id);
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

    def append_turn(self, session_id: str, user: Any, assistant: Any) -> None:
        # Atomic two-insert commit for a turn
        with self.db:
            self.db.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, "user", json.dumps(user, ensure_ascii=False) if not isinstance(user, str) else user)
            )
            self.db.execute(
                "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
                (session_id, "assistant", json.dumps(assistant, ensure_ascii=False) if not isinstance(assistant, str) else assistant)
            )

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

    def load_limited(self, session_id: str, *, limit_rows: int = 32, max_bytes: int = 64*1024) -> dict[str, Any]:
        """Budget-aware load: recent completed user/assistant pairs, bounded by rows and bytes."""
        row = self.db.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if row is None:
            raise KeyError(session_id)
        # Fetch recent messages in reverse order using index
        cur = self.db.execute(
            "SELECT id, role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit_rows*4))  # oversample for pair completion
        rows = cur.fetchall()
        # Build messages in chronological order, keep only completed pairs
        msgs = []
        buf = []
        for r in reversed(rows):
            try:
                content = json.loads(r["content"])
            except (json.JSONDecodeError, TypeError):
                content = r["content"]
            buf.append({"role": r["role"], "content": content, "id": r["id"]})
        # Keep completed pairs
        filtered = []
        i = 0
        while i < len(buf)-1:
            if buf[i]["role"] == "user" and buf[i+1]["role"] == "assistant":
                filtered.append(buf[i]); filtered.append(buf[i+1]); i+=2
            else:
                # skip orphan
                i+=1
        # Apply row limit
        if len(filtered) > limit_rows:
            filtered = filtered[-limit_rows:]
        # Apply byte budget
        payload = json.dumps(filtered, ensure_ascii=False, separators=(",",":")).encode()
        while len(payload) > max_bytes and len(filtered) > 2:
            filtered = filtered[2:]  # drop oldest pair
            payload = json.dumps(filtered, ensure_ascii=False, separators=(",",":")).encode()
        return {"id": row["id"], "created_at": row["created_at"], "model": row["model"],
                "messages": [{"role": m["role"], "content": m["content"]} for m in filtered]}

    def list(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute("SELECT * FROM sessions ORDER BY created_at")]

    def clear(self, session_id: str) -> None:
        self.db.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        self.db.commit()