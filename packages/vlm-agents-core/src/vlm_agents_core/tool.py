"""Tool registry and model-driven tool loop (OpenCode tool.ts analogue)."""
from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

Handler = Callable[[dict[str, Any]], Any]


class ToolRegistry:
    def __init__(self, gate=None) -> None:
        self._tools: dict[str, tuple[Handler, str, bool, dict[str, Any]]] = {}
        self.gate = gate

    def register(self, name: str, handler: Handler, *, description: str = "",
                 write: bool = False, parameters: dict[str, Any] | None = None) -> None:
        self._tools[name] = (handler, description, write, parameters or
                             {"type": "object", "properties": {}, "required": []})

    def is_write(self, name: str) -> bool:
        return self._tools[name][2]

    def definitions(self) -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {"name": name, "description": desc,
                                              "parameters": params}}
            for name, (_, desc, _, params) in self._tools.items()
        ]

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        if name not in self._tools:
            raise KeyError(name)
        if self.gate is not None and not self.gate.check(name, write=self.is_write(name)):
            raise PermissionError(f"거부됨: {name}")
        result = self._tools[name][0](args)
        if isinstance(result, Awaitable):
            result = await result
        return result


async def run_tool_loop(model_fn, registry: ToolRegistry, messages: list[dict[str, Any]],
                        max_steps: int = 8, gate=None) -> str:
    """model_fn(messages, tools) -> assistant message dict with optional tool_calls.

    When a PermissionGate is supplied, every handler call is checked first;
    denied calls never reach the handler.
    """
    history = list(messages)
    for _ in range(max_steps):
        reply = await model_fn(history, registry.definitions())
        history.append(reply)
        calls = reply.get("tool_calls") or []
        if not calls:
            return reply.get("content") or ""
        for call in calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {}
            if gate is not None and name in registry._tools and not gate.check(name, write=registry.is_write(name)):
                history.append({"role": "tool", "tool_call_id": call.get("id", ""),
                                "content": "거부됨: 권한이 없습니다."})
                continue
            try:
                result = await registry.call(name, args)
            except Exception as exc:  # noqa: BLE001 - surface tool errors to the model
                result = f"오류: {exc}"
            history.append({"role": "tool", "tool_call_id": call.get("id", ""),
                            "content": result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)})
    return "중단됨: 도구 호출 한도 초과"