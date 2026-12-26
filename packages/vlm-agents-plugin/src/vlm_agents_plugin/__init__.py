"""Plugin entry points built on vlm_agents_core.plugin.HookRegistry."""
from __future__ import annotations

from vlm_agents_core.plugin import HookRegistry


def default_hooks() -> HookRegistry:
    return HookRegistry()