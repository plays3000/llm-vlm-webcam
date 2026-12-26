"""Permission gate for tool calls (OpenCode permission.ts analogue)."""
from __future__ import annotations

from typing import Literal

Mode = Literal["allow", "ask", "deny"]


class PermissionGate:
    def __init__(self, mode: Mode = "ask") -> None:
        self.mode = mode

    def check(self, name: str, *, write: bool) -> bool:
        if self.mode == "allow":
            return True
        if self.mode == "deny":
            return False
        # ask mode: reads are free, writes need explicit approval by the caller.
        return not write

    async def confirm(self, name: str, *, write: bool, prompt) -> bool:
        if self.check(name, write=write):
            return True
        return bool(await prompt(f"{name} 도구를 실행할까요? (y/N) ")) if write else False