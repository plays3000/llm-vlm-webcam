"""Watch state machine: consecutive confirmation + cooldown (extracted from the original CLI analyze loop)."""
from __future__ import annotations

from vlm_agents_schema import Verdict, WatchRule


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
        else:  # unknown: keep counter, do not fire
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