"""Hook registry for plugins (OpenCode plugin.ts analogue)."""
from __future__ import annotations

from collections import defaultdict
from typing import Callable


class HookRegistry:
    def __init__(self) -> None:
        self._hooks: dict[str, list[Callable]] = defaultdict(list)

    def on(self, event: str, handler: Callable) -> None:
        self._hooks[event].append(handler)

    def emit(self, event: str, *args, **kwargs):
        return [handler(*args, **kwargs) for handler in self._hooks.get(event, [])]