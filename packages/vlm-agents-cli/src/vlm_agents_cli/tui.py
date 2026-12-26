"""prompt-toolkit REPL (OpenCode tui analogue)."""
from __future__ import annotations

import asyncio as aio
import os
import re
from pathlib import Path

import httpx
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.patch_stdout import patch_stdout

from vlm_agents_core.config import load_config
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.provider import RadianceProvider
from vlm_agents_core.session import SessionStore

from .app import App, error_text
from .commands import HELP


async def main() -> None:
    cfg = load_config(Path("vlm-agents.toml") if Path("vlm-agents.toml").is_file() else None)
    home = cfg.home
    home.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=120, trust_env=False) as http:
        provider = RadianceProvider(http, api_key=cfg.api_key)
        app = App(provider, SessionStore(home / "sessions.db"),
                  EventLedger(home / "events.db"), http=http)
        session = PromptSession(
            completer=WordCompleter(re.findall(r"/[a-z]+", HELP.split("환경 변수")[0]), WORD=True),
            complete_while_typing=False)
        print("vlm-agents CLI   /help 명령어   /quit 종료   |   세션·이벤트 SQLite 저장")
        with patch_stdout():
            try:
                if cfg.url:
                    try:
                        await app.command("/connect " + cfg.url)
                    except Exception as exc:  # noqa: BLE001
                        print(error_text(exc))
                while True:
                    try:
                        line = (await session.prompt_async("vlm-agents> ")).strip()
                        if line in ("/quit", "/exit"):
                            break
                        if line:
                            await app.command(line)
                    except EOFError:
                        break
                    except KeyboardInterrupt:
                        print("입력 취소")
                    except Exception as exc:  # noqa: BLE001
                        print("오류 ·", error_text(exc))
            finally:
                await app.stop()


def run() -> None:
    try:
        aio.run(main())
    except KeyboardInterrupt:
        pass
    except ValueError as exc:
        raise SystemExit(error_text(exc)) from exc