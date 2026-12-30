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

    def _validate_args(self, parameters: dict[str, Any], args: Any) -> None:
        if not isinstance(args, dict):
            raise ValueError("arguments must be an object")
        properties = parameters.get("properties", {})
        required = parameters.get("required", [])
        additional_allowed = parameters.get("additionalProperties", True)
        for r in required:
            if r not in args:
                raise ValueError(f"missing required property: {r}")
        if not additional_allowed:
            for k in args:
                if k not in properties:
                    raise ValueError(f"additional property not allowed: {k}")
        # Simple type check for declared properties
        for k, v in args.items():
            prop = properties.get(k)
            if prop and isinstance(prop, dict):
                expected = prop.get("type")
                if expected == "string" and not isinstance(v, str):
                    raise ValueError(f"property {k} must be string")
                if expected == "integer" and not isinstance(v, int):
                    raise ValueError(f"property {k} must be integer")
                if expected == "boolean" and not isinstance(v, bool):
                    raise ValueError(f"property {k} must be boolean")

    async def call(self, name: str, args: dict[str, Any]) -> Any:
        if name not in self._tools:
            raise KeyError(name)
        handler, _, write, parameters = self._tools[name]
        # Argument validation before permission check
        self._validate_args(parameters, args)
        # Permission check: explicit gate or default deny writes
        if self.gate is not None:
            allowed = self.gate.check(name, write=write)
        else:
            allowed = not write  # deny writes when no gate
        if not allowed:
            raise PermissionError(f"거부됨: {name}")
        result = handler(args)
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
                args_raw = fn.get("arguments")
                if not isinstance(args_raw, str):
                    raise ValueError("arguments must be a JSON string")
                args = json.loads(args_raw or "{}")
            except (json.JSONDecodeError, ValueError) as exc:
                # Invalid arguments: do not invoke handler
                history.append({"role": "tool", "tool_call_id": call.get("id", ""),
                                "content": f"오류: 잘못된 arguments: {exc}"})
                continue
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