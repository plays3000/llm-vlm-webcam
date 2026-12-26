"""Per-job shell output panel (OpenCode terminal panel analogue)."""
from __future__ import annotations

from textual.widgets import Static


class TerminalPanel(Static):
    def __init__(self) -> None:
        super().__init__(id="terminal-panel")

    def show_job(self, job_id: str, status: str, output: str, *, truncated: bool = False) -> None:
        suffix = "\n… (출력 잘림 — /output으로 이어 읽기)" if truncated else ""
        self.update(f"[{job_id}] {status}\n{output}{suffix}")