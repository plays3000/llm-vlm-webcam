"""Watch state machine: consecutive confirmation + cooldown (extracted from the original CLI analyze loop)."""
from __future__ import annotations

from vlm_agents_schema import EventRecord, Verdict, WatchRule

from .memory import EventLedger


class WatchStateMachine:
    def __init__(self, rule: WatchRule) -> None:
        self.rule = rule
        self.hits = 0
        self.last_fired_at: float | None = None
        self.active = False

    def observe(self, verdict: Verdict, *, now: float) -> bool:
        if verdict.state == "yes":
            self.hits += 1
        elif verdict.state == "no":
            self.hits = 0
            self.active = False
        else:  # unknown: break the consecutive run, keep active/cooldown state
            self.hits = 0
            return False
        if self.hits < self.rule.confirm or self.active:
            return False
        if self.last_fired_at is not None and now - self.last_fired_at < self.rule.cooldown_sec:
            return False
        self.last_fired_at = now
        self.active = True
        return True

    def reset(self) -> None:
        self.hits = 0
        self.active = False


def process_verdict(machine: WatchStateMachine, verdict: Verdict, *,
                    monotonic_now: float, detected_at: str, session_id: str,
                    source: str, ledger: EventLedger) -> EventRecord | None:
    """Single recording path for LAMP and chat watchers.

    Returns the stored record (with ledger id) only when the machine fires.
    Parse failures are handled by callers as an unknown verdict.
    """
    if not machine.observe(verdict, now=monotonic_now):
        return None
    event = EventRecord(
        session_id=session_id, label=machine.rule.prompt,
        severity=machine.rule.severity, reason=verdict.summary,
        detected_at=detected_at, source=source)
    event_id = ledger.record(event)
    return EventRecord(id=event_id, session_id=event.session_id, label=event.label,
                       severity=event.severity, reason=event.reason,
                       detected_at=event.detected_at, source=event.source)