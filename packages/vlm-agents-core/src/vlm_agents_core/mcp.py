"""MCP server over the event ledger (stdio JSON-RPC, read-only)."""
from __future__ import annotations

import json

from .event_tools import EVENT_TOOLS, ToolArgError, call_event_tool
from .memory import EventLedger

_TOOLS = EVENT_TOOLS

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

    def _call(self, name: str, args: dict) -> dict:
        if not isinstance(args, dict):
            raise MCPError(-32602, "arguments must be an object")
        try:
            return call_event_tool(self.ledger, self.session_id, name, args)
        except ToolArgError as exc:
            raise MCPError(-32602, str(exc)) from exc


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