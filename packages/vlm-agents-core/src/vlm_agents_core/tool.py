"""Tool registry and model-driven tool loop (OpenCode tool.ts analogue)."""
from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

Handler = Callable[[dict[str, Any]], Any]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, tuple[Handler, str, bool]] = {}

    def register(self, name: str, handler: Handler, *, description: str = "",
                 write: bool = False) -> None:
        self._tools[name] = (handler, description, write)

    def is_write(self, name: str) -> bool:
        return self._tools[name][2]

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {"name": name, "description": desc,
                                              "parameters": {"type": "object", "properties": {}}}}
            for name, (_, desc, _) in self._tools.items()
        ]

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        if name not in self._tools:
            raise KeyError(name)
        result = self._tools[name][0](args)
        if isinstance(result, Awaitable):
            result = await result
        return result


async def run_tool_loop(model_fn, registry: ToolRegistry, messages: list[dict[str, Any]],
                        max_steps: int = 8) -> str:
    """model_fn(messages, tools) -> assistant message dict with optional tool_calls."""
    history = list(messages)
    for _ in range(max_steps):
        reply = await model_fn(history, registry.definitions())
        history.append(reply)
        calls = reply.get("tool_calls") or []
        if not calls:
            return reply.get("content") or ""
        for call in calls:
            fn = call.get("function", {})
            args = json.loads(fn.get("arguments") or "{}")
            result = await registry.call(fn["name"], args)
            history.append({"role": "tool", "tool_call_id": call.get("id", ""),
                            "content": result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)})
    return ""