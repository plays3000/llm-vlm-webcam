"""Shared schemas for the vlm-agents harness. Timestamp-and-text only: no image fields."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Literal

Severity = Literal["info", "warning", "critical"]
VerdictState = Literal["yes", "no", "unknown"]
REASONING_LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh")


def parse_reasoning(value: str) -> str:
    if not isinstance(value, str) or value.strip().lower() not in REASONING_LEVELS:
        raise ValueError("추론 단계는 " + ", ".join(REASONING_LEVELS) + " 중 선택하세요.")
    return value.strip().lower()
_SEVERITIES = ("info", "warning", "critical")
_STATES = ("yes", "no", "unknown")
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")


def clean_text(s: Any) -> str:
    return _CTRL.sub("", str(s))


def _require_text(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    if "\n" in value or "\r" in value or "\x00" in value:
        raise ValueError(f"{name} must be a single line")
    return value


@dataclass(frozen=True)
class WatchRule:
    prompt: str
    interval_sec: int = 5
    confirm: int = 2
    cooldown_sec: int = 60
    severity: Severity = "info"
    enabled: bool = True
    id: str = ""
    webhook_url: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.prompt, "prompt")
        if len(self.prompt) > 500:
            raise ValueError("prompt must be at most 500 characters")
        if type(self.interval_sec) is not int or not 3 <= self.interval_sec <= 60:
            raise ValueError("interval_sec must be an int 3..60")
        if type(self.confirm) is not int or not 1 <= self.confirm <= 5:
            raise ValueError("confirm must be an int 1..5")
        if type(self.cooldown_sec) is not int or not 0 <= self.cooldown_sec <= 600:
            raise ValueError("cooldown_sec must be an int 0..600")
        if type(self.enabled) is not bool:
            raise ValueError("enabled must be a bool")
        if self.severity not in _SEVERITIES:
            raise ValueError(f"severity must be one of {_SEVERITIES}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "prompt": self.prompt,
            "interval_sec": self.interval_sec, "confirm": self.confirm,
            "cooldown_sec": self.cooldown_sec, "severity": self.severity,
            "enabled": self.enabled, "webhook_url": self.webhook_url,
        }


@dataclass(frozen=True)
class Verdict:
    state: VerdictState
    summary: str

    @classmethod
    def parse(cls, raw: str) -> "Verdict":
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("이벤트 JSON 형식 불일치")
        text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip())
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            raise ValueError("이벤트 JSON 형식 불일치")
        if not isinstance(data, dict):
            raise ValueError("이벤트 JSON 형식 불일치")
        state = data.get("state")
        summary = data.get("summary")
        if state not in _STATES or not isinstance(summary, str):
            raise ValueError("이벤트 JSON 형식 불일치")
        # Normalize control chars and trim for validation, matching backend/src/watch.ts
        # Remove control chars for length/emptiness check
        summary_for_check = re.sub(r"[\x00-\x1f]", "", summary)
        if not summary_for_check.strip():
            raise ValueError("이벤트 JSON 형식 불일치")
        if len(summary_for_check) > 180:
            raise ValueError("이벤트 JSON 형식 불일치")
        # Final summary: replace control chars with space, then slice
        normalized = re.sub(r"[\x00-\x1f]", " ", summary)
        normalized = normalized.replace("\n", " ").strip()[:180]
        return cls(state=state, summary=normalized)


@dataclass(frozen=True)
class EventRecord:
    """Timestamp-and-text only. Deliberately has no image/jpeg/snapshot field."""

    session_id: str
    label: str
    severity: Severity
    reason: str
    detected_at: str
    estimated_start_at: str | None = None
    last_seen_at: str | None = None
    source: str = "chat"
    id: int | None = None

    def __post_init__(self) -> None:
        if self.severity not in _SEVERITIES:
            raise ValueError(f"severity must be one of {_SEVERITIES}")
        if not self.session_id or not self.detected_at:
            raise ValueError("session_id and detected_at are required")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "session_id": self.session_id, "label": self.label,
            "severity": self.severity, "reason": self.reason,
            "detected_at": self.detected_at,
            "estimated_start_at": self.estimated_start_at,
            "last_seen_at": self.last_seen_at, "source": self.source,
        }


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Message:
    role: str
    content: str | list[dict[str, Any]]