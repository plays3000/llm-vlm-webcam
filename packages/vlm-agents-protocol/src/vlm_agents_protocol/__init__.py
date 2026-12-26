"""Wire types shared between CLI, server, SDK and core (OpenCode protocol analogue)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChatRequest:
    model: str
    messages: list[dict[str, Any]]
    stream: bool = False
    max_tokens: int = 1024
    reasoning_effort: str | None = None
    tools: list[dict[str, Any]] | None = None
    tool_choice: str | dict[str, Any] | None = None


@dataclass(frozen=True)
class LampFrameRequest:
    session: str
    jpeg: str  # base64, 448x336 JPEG only


@dataclass(frozen=True)
class LampAskRequest:
    session: str
    question: str
    max_tokens: int | None = None


@dataclass(frozen=True)
class LampStats:
    n: int = 0
    ms: float = 0.0
    fps: float = 0.0
    segments: int = 0
    visual: int = 0
    compression: float = 0.0
    merged: float = 0.0
    evicted: int = 0
    reuse: float = 0.0
    kv_bytes: int = 0
    sim: float = 0.0

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "LampStats":
        d = data or {}
        return cls(
            n=int(d.get("n", 0)), ms=float(d.get("ms", 0.0)),
            fps=float(d.get("fps", 0.0)), segments=int(d.get("segments", 0)),
            visual=int(d.get("visual", 0)),
            compression=float(d.get("compression", 0.0)),
            merged=float(d.get("merged", 0.0)), evicted=int(d.get("evicted", 0)),
            reuse=float(d.get("reuse", 0.0)), kv_bytes=int(d.get("kv_bytes", 0)),
            sim=float(d.get("sim", 0.0)),
        )


@dataclass(frozen=True)
class LampAskResult:
    answer: str
    finish_reason: str = "stop"
    stats: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ModelInfo:
    id: str
    lamp: bool = False
    chat: bool = False
    fps: int = 2