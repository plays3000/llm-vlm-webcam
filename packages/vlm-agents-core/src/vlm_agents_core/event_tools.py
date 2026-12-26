"""Shared read-only event tools for MCP and /agent (single validation path)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .memory import EventLedger

EVENT_TOOLS = [
    {"name": "search_events", "description": "Search recorded events by text (session-scoped).",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"], "additionalProperties": False}},
    {"name": "get_timeline", "description": "List events in a UTC time range (session-scoped).",
     "inputSchema": {"type": "object", "properties": {
         "from": {"type": "string"}, "to": {"type": "string"}},
         "additionalProperties": False}},
    {"name": "get_identity_history", "description": "First/last seen and count for a label (session-scoped).",
     "inputSchema": {"type": "object", "properties": {"label": {"type": "string"}},
                     "required": ["label"], "additionalProperties": False}},
]


class ToolArgError(ValueError):
    pass


def _require_text(args: dict, key: str) -> str:
    value = args.get(key)
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 500:
        raise ToolArgError(f"invalid argument: {key}")
    return value.strip()


def _parse_time(value, key: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolArgError(f"invalid argument: {key}")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ToolArgError(f"invalid argument: {key}") from exc
    if parsed.tzinfo is None:
        raise ToolArgError(f"invalid argument: {key} (timezone required)")
    return parsed.astimezone(timezone.utc).isoformat()


def _reject_unknown(args: dict, allowed: set[str]) -> None:
    extra = set(args) - allowed
    if extra:
        raise ToolArgError(f"unknown argument(s): {', '.join(sorted(extra))}")


def call_event_tool(ledger: EventLedger, session_id: str | None, name: str,
                    arguments: dict) -> dict:
    """Session-scoped read-only dispatch. session_id=None means explicit all-sessions mode."""
    if not isinstance(arguments, dict):
        raise ToolArgError("arguments must be an object")
    if name == "search_events":
        _reject_unknown(arguments, {"text"})
        payload = [r.to_dict() for r in ledger.search(
            _require_text(arguments, "text"), session_id=session_id, limit=20)]
    elif name == "get_timeline":
        _reject_unknown(arguments, {"from", "to"})
        start = _parse_time(arguments.get("from"), "from")
        end = _parse_time(arguments.get("to"), "to")
        if start and end and start > end:
            raise ToolArgError("invalid range: from must be <= to")
        payload = [r.to_dict() for r in ledger.query(
            start, end, session_id=session_id, limit=20)]
    elif name == "get_identity_history":
        _reject_unknown(arguments, {"label"})
        label = _require_text(arguments, "label")
        first, last, count = ledger.first_last(label, session_id=session_id)
        payload = {"label": label, "first_seen": first, "last_seen": last, "count": count}
    else:
        raise ToolArgError(f"unknown tool: {name}")
    return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}