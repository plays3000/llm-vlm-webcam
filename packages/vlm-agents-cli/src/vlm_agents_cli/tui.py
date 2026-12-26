"""Entry point: full-screen Textual UI on a TTY, prompt-toolkit REPL otherwise."""
from __future__ import annotations

import asyncio as aio
import os
import re
import sys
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


def _build_app() -> tuple[App, httpx.AsyncClient]:
    cfg = load_config(Path("vlm-agents.toml") if Path("vlm-agents.toml").is_file() else None)
    home = cfg.home
    home.mkdir(parents=True, exist_ok=True)
    http = httpx.AsyncClient(timeout=120, trust_env=False)
    provider = RadianceProvider(http, api_key=cfg.api_key)
    return App(provider, SessionStore(home / "sessions.db"),
               EventLedger(home / "events.db"), http=http), http


async def _legacy_main() -> None:
    app, http = _build_app()
    session = PromptSession(
        completer=WordCompleter(re.findall(r"/[a-z]+", HELP.split("환경 변수")[0]), WORD=True),
        complete_while_typing=False)
    print("vlm-agents CLI   /help 명령어   /quit 종료   |   세션·이벤트 SQLite 저장")
    with patch_stdout():
        try:
            cfg = load_config(Path("vlm-agents.toml") if Path("vlm-agents.toml").is_file() else None)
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
            await http.aclose()


def _argv_action(argv: list[str]) -> str:
    if len(argv) > 1 and argv[1] == "mcp":
        return "mcp"
    if len(argv) > 1 and argv[1] in ("-h", "--help", "help"):
        return "help"
    return "repl"


def _run_mcp() -> None:
    from vlm_agents_core.mcp import MCPServer, serve_stdio

    cfg = load_config(Path("vlm-agents.toml") if Path("vlm-agents.toml").is_file() else None)
    cfg.home.mkdir(parents=True, exist_ok=True)
    aio.run(serve_stdio(MCPServer(EventLedger(cfg.home / "events.db"))))


def run() -> None:
    action = _argv_action(sys.argv)
    if action == "help":
        print(HELP)
        return
    if action == "mcp":
        _run_mcp()
        return
    if not sys.stdout.isatty():
        try:
            aio.run(_legacy_main())
        except KeyboardInterrupt:
            pass
        except ValueError as exc:
            raise SystemExit(error_text(exc)) from exc
        return
    from .tui_app import VlmAgentsApp

    async def _launch() -> None:
        app, http = _build_app()
        try:
            cfg = load_config(Path("vlm-agents.toml") if Path("vlm-agents.toml").is_file() else None)
            if cfg.url:
                try:
                    await app.command("/connect " + cfg.url)
                except Exception as exc:  # noqa: BLE001
                    print(error_text(exc))
            await VlmAgentsApp(app).run_async()
        finally:
            await app.stop()
            await http.aclose()

    try:
        aio.run(_launch())
    except KeyboardInterrupt:
        pass
    except ValueError as exc:
        raise SystemExit(error_text(exc)) from exc