"""MCP server over the event ledger (stdio JSON-RPC, read-only)."""
from __future__ import annotations

import json
from datetime import datetime

from .memory import EventLedger

_TOOLS = [
    {"name": "search_events", "description": "Search recorded events by text (session-scoped).",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}},
                     "required": ["text"]}},
    {"name": "get_timeline", "description": "List events in a UTC time range (session-scoped).",
     "inputSchema": {"type": "object", "properties": {
         "from": {"type": "string"}, "to": {"type": "string"}}}},
    {"name": "get_identity_history", "description": "First/last seen and count for a label (session-scoped).",
     "inputSchema": {"type": "object", "properties": {"label": {"type": "string"}},
                     "required": ["label"]}},
]

_SUPPORTED_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18")


class MCPError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code


class MCPServer:
    def __init__(self, ledger: EventLedger, *, session_id: str | None = None) -> None:
        self.ledger = ledger
        self.session_id = session_id

    def handle(self, method: str, params: dict) -> dict:
        if method == "initialize":
            requested = params.get("protocolVersion", "2024-11-05")
            if requested not in _SUPPORTED_PROTOCOLS:
                raise MCPError(-32602, f"unsupported protocol version: {requested}")
            return {"protocolVersion": requested,
                    "serverInfo": {"name": "vlm-agents", "version": "0.1.0"},
                    "capabilities": {"tools": {}}}
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": _TOOLS}
        if method == "tools/call":
            return self._call(params.get("name", ""), params.get("arguments") or {})
        raise MCPError(-32601, f"method not found: {method}")

    @staticmethod
    def _require_text(args: dict, key: str, *, max_len: int = 500) -> str:
        value = args.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > max_len:
            raise MCPError(-32602, f"invalid argument: {key}")
        return value

    @staticmethod
    def _parse_time(value, key: str) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str):
            raise MCPError(-32602, f"invalid argument: {key}")
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
        except ValueError as exc:
            raise MCPError(-32602, f"invalid argument: {key}") from exc

    def _call(self, name: str, args: dict) -> dict:
        if name == "search_events":
            payload = [r.to_dict() for r in self.ledger.search(
                self._require_text(args, "text"), session_id=self.session_id, limit=20)]
        elif name == "get_timeline":
            start = self._parse_time(args.get("from"), "from")
            end = self._parse_time(args.get("to"), "to")
            if start and end and start > end:
                raise MCPError(-32602, "invalid range: from must be <= to")
            payload = [r.to_dict() for r in self.ledger.query(
                start, end, session_id=self.session_id, limit=20)]
        elif name == "get_identity_history":
            label = self._require_text(args, "label")
            first, last, count = self.ledger.first_last(label, session_id=self.session_id)
            payload = {"label": label, "first_seen": first, "last_seen": last, "count": count}
        else:
            raise MCPError(-32602, f"unknown tool: {name}")
        return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


async def serve_stdio(server: MCPServer) -> None:
    """JSON-RPC over stdio, one request per line. stdout carries JSON-RPC only."""
    import sys
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32700, "message": "parse error"}}), flush=True)
            continue
        if not isinstance(req, dict):
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32600, "message": "invalid request"}}), flush=True)
            continue
        if "id" not in req:  # notification: never respond
            continue
        try:
            result = server.handle(req.get("method", ""), req.get("params") or {})
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result}), flush=True)
        except MCPError as exc:
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"),
                              "error": {"code": exc.code, "message": str(exc)}}), flush=True)
        except Exception as exc:  # noqa: BLE001 - JSON-RPC error envelope
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"),
                              "error": {"code": -32603, "message": str(exc)}}), flush=True)