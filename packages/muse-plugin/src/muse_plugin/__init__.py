"""Plugin entry points built on muse_core.plugin.HookRegistry."""
from __future__ import annotations

from muse_core.plugin import HookRegistry


def default_hooks() -> HookRegistry:
    return HookRegistry()