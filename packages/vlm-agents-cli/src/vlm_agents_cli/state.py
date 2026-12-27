"""Pure formatting helpers bridging App/core state to TUI widgets (testable, no Textual)."""
from __future__ import annotations

from vlm_agents_core.memory import EventLedger
from vlm_agents_core.session import SessionStore


def should_show_sidebar(width: int, *, explicit: bool | None = None) -> bool:
    """OpenCode/Hermes pattern: sidebar only on wide terminals unless toggled."""
    if explicit is not None:
        return explicit
    return width >= 120


def format_header(provider, *, watch_state: str, stats=None) -> str:
    parts = [f"vlm-agents · {provider.model or '(모델 미선택)'}"]
    if getattr(provider, "lamp", False):
        parts.append(f"LAMP · fps {getattr(provider, 'fps', 2)}")
    parts.append(f"감시: {watch_state}")
    if stats is not None:
        parts.append(f"segments {stats.segments} · sim {stats.sim:.2f}")
    return "  |  ".join(parts)


def format_event_rows(ledger: EventLedger, session_id: str, limit: int = 20) -> list[list[str]]:
    rows = []
    for r in ledger.query(session_id=session_id, limit=limit):
        rows.append([r.detected_at[11:19], r.label, r.severity, r.reason[:40]])
    return rows


def format_session_rows(store: SessionStore, *, current: str | None = None) -> list[list[str]]:
    return [[("● " if s["id"] == current else "  ") + s["id"][:8],
             s["created_at"][:19], s.get("model", "")] for s in store.list()]


def format_watch_panel(*, rule: str, state: str, confirm: int, cooldown_sec: int) -> str:
    if not rule:
        return "감시 규칙: 미설정 (/rule 조건)"
    return f"조건: {rule}\n상태: {state}\n확인 {confirm}회 · 쿨다운 {cooldown_sec}초"