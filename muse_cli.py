#!/usr/bin/env python3
"""Thin entry shim: the implementation lives in packages/muse-cli (OpenCode cli analogue).

Usage: uv run muse_cli.py   (or: PYTHONPATH=packages/*/src python3 muse_cli.py)
"""
from musecli.tui import run

if __name__ == "__main__":
    run()