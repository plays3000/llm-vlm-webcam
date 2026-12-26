"""In-process event bus (OpenCode bus.ts analogue)."""
from __future__ import annotations

from collections import defaultdict
from typing import Callable


class Bus:
    def __init__(self) -> None:
        self._subs: dict[str, list[Callable]] = defaultdict(list)

    def subscribe(self, topic: str, handler: Callable) -> None:
        if handler not in self._subs[topic]:
            self._subs[topic].append(handler)

    def unsubscribe(self, topic: str, handler: Callable) -> None:
        if handler in self._subs[topic]:
            self._subs[topic].remove(handler)

    def publish(self, topic: str, payload) -> None:
        for handler in list(self._subs.get(topic, [])):
            handler(payload)