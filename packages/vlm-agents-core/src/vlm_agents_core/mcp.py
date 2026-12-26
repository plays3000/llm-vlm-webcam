"""Minimal MCP server over the event ledger (tools/list, tools/call, initialize, ping)."""
from __future__ import annotations

import json

from .memory import EventLedger

_TOOLS = [
    {"name": "search_events", "description": "Search recorded events by text.",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}}},
    {"name": "get_timeline", "description": "List events in a time range.",
     "inputSchema": {"type": "object", "properties": {
         "from": {"type": "string"}, "to": {"type": "string"}}}},
    {"name": "get_identity_history", "description": "First/last seen and count for a label.",
     "inputSchema": {"type": "object", "properties": {"label": {"type": "string"}}}},
]


class MCPServer:
    def __init__(self, ledger: EventLedger) -> None:
        self.ledger = ledger

    def handle(self, method: str, params: dict) -> dict:
        if method == "initialize":
            return {"protocolVersion": "2024-11-05", "serverInfo": {"name": "vlm-agents", "version": "0.1.0"},
                    "capabilities": {"tools": {}}}
        if method == "ping":
            return {}
        if method == "tools/list":
            return {"tools": _TOOLS}
        if method == "tools/call":
            return self._call(params.get("name", ""), params.get("arguments") or {})
        raise KeyError(method)

    def _call(self, name: str, args: dict) -> dict:
        if name == "search_events":
            payload = [r.to_dict() for r in self.ledger.search(args.get("text", ""))]
        elif name == "get_timeline":
            payload = [r.to_dict() for r in self.ledger.query(args.get("from"), args.get("to"))]
        elif name == "get_identity_history":
            first, last, count = self.ledger.first_last(args.get("label", ""))
            payload = {"label": args.get("label", ""), "first_seen": first,
                       "last_seen": last, "count": count}
        else:
            raise KeyError(name)
        return {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]}


async def serve_stdio(server: MCPServer) -> None:
    """JSON-RPC over stdio, one request per line. Used by `vlm-agents mcp`."""
    import sys
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            result = server.handle(req.get("method", ""), req.get("params") or {})
            print(json.dumps({"jsonrpc": "2.0", "id": req.get("id"), "result": result}), flush=True)
        except Exception as exc:  # noqa: BLE001 - JSON-RPC error envelope
            print(json.dumps({"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32603, "message": str(exc)}}), flush=True)