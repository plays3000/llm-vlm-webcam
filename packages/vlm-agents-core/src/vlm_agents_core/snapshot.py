"""Frame ring buffer and motion gating (extracted from the original CLI watch loop)."""
from __future__ import annotations

from collections import deque
from typing import Generic, TypeVar

T = TypeVar("T")


class FrameBuffer(Generic[T]):
    def __init__(self, maxlen: int = 20) -> None:
        self._buf: deque[T] = deque(maxlen=maxlen)

    def append(self, item: T) -> None:
        self._buf.append(item)

    def extend(self, items) -> None:
        self._buf.extend(items)

    def recent(self, n: int) -> list[T]:
        return list(self._buf)[-n:] if n else []

    def clear(self) -> None:
        self._buf.clear()

    def __len__(self) -> int:
        return len(self._buf)

    def __iter__(self):
        return iter(self._buf)

    def __getitem__(self, index):
        return list(self._buf)[index]


def motion_diff(prev: bytes | None, cur: bytes) -> float:
    """Mean absolute byte difference in [0, 1]; 0 when no previous frame."""
    if prev is None or len(prev) != len(cur) or not cur:
        return 0.0
    return sum(abs(a - b) for a, b in zip(prev, cur)) / (255.0 * len(cur))