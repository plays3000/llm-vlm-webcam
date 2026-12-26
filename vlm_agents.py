#!/usr/bin/env python3
"""Thin entry shim: the implementation lives in packages/vlm-agents-cli (OpenCode cli analogue).

Usage: vlm-agents   (or: uv run vlm_agents.py)
"""
from vlm_agents_cli.tui import run

if __name__ == "__main__":
    run()