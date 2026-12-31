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

from datetime import datetime, timezone

from vlm_agents_core.config import load_config
from vlm_agents_core.memory import EventLedger
from vlm_agents_core.provider import RadianceProvider
from vlm_agents_core.session import SessionStore
from vlm_agents_schema import WatchRule

from .app import App, error_text
from .commands import HELP


def _build_app() -> tuple[App, httpx.AsyncClient, object]:
    cfg = load_config(None)
    home = cfg.home
    home.mkdir(parents=True, exist_ok=True)
    http = httpx.AsyncClient(timeout=120, trust_env=False)
    provider = RadianceProvider(http, api_key=cfg.api_key)
    app = App(provider, SessionStore(home / "sessions.db"),
              EventLedger(home / "events.db"), http=http)
    app.reasoning_effort = cfg.reasoning_effort
    app.config = cfg
    app.camera = cfg.camera
    return app, http, cfg


async def _legacy_main() -> None:
    app, http, cfg = _build_app()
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
            await http.aclose()


def _argv_action(argv: list[str]) -> str:
    if len(argv) > 1 and argv[1] == "mcp":
        return "mcp"
    if len(argv) > 1 and argv[1] in ("-h", "--help", "help"):
        return "help"
    if len(argv) > 1 and argv[1] in ("doctor", "watch", "serve", "dashboard", "status", "stop", "shutdown", "run"):
        return argv[1]
    return "repl"


async def _run_doctor_cli() -> int:
    app, http, cfg = _build_app()
    try:
        if cfg.url:
            try:
                await app.command("/connect " + cfg.url)
            except Exception:  # noqa: BLE001 - doctor reports, never crashes
                pass
        for line in await app.doctor():
            print(line)
        return 0
    finally:
        await app.stop()
        await http.aclose()


async def _run_watch_cli(argv: list[str]) -> int:
    """Non-interactive watch: `vlm-agents watch --prompt ... [--json]`. Exit codes: 0 ok, 1 op, 2 usage."""
    import argparse
    import json
    import secrets

    parser = argparse.ArgumentParser(prog="vlm-agents watch")
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--interval", type=int, default=5)
    parser.add_argument("--confirm", type=int, default=2)
    parser.add_argument("--cooldown", type=int, default=60)
    parser.add_argument("--severity", default="info")
    parser.add_argument("--json", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        rule = WatchRule(prompt=args.prompt, interval_sec=args.interval,
                         confirm=args.confirm, cooldown_sec=args.cooldown,
                         severity=args.severity)  # type: ignore[arg-type]
    except ValueError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2
    cfg = load_config(None)
    home = cfg.home
    home.mkdir(parents=True, exist_ok=True)
    run_id = "run-" + secrets.token_hex(8)

    def emit(obj: dict) -> None:
        if args.json:
            print(json.dumps(obj, ensure_ascii=False), flush=True)

    async with httpx.AsyncClient(timeout=240, trust_env=False) as http:
        provider = RadianceProvider(http, api_key=cfg.api_key)
        # Human output goes to stderr in JSON mode to keep stdout clean
        def stderr_out(*a, **k):
            print(*a, file=sys.stderr, **k)
        app = App(provider, SessionStore(home / "sessions.db"),
                  EventLedger(home / "events.db"), http=http, out=stderr_out)
        app.reasoning_effort = cfg.reasoning_effort
        app.config = cfg
        app.camera = cfg.camera
        app.on_event = lambda record: emit({
            "v": 1, "type": "event.recorded",
            "at": datetime.now(timezone.utc).isoformat(),
            "run_id": run_id, "session_id": app.session_id,
            "event_id": record.id, "label": record.label,
            "reason": record.reason, "severity": record.severity,
            "source": record.source})
        started = False
        try:
            await provider.connect(cfg.url, model=cfg.model)
            app.set_rule(rule)
            await app.start_watch()
            started = True
            emit({"v": 1, "type": "watch.started", "at": datetime.now(timezone.utc).isoformat(),
                  "run_id": run_id, "session_id": app.session_id})
            if app.job is not None:
                await app.job
        except KeyboardInterrupt:
            return 130
        except Exception as exc:  # noqa: BLE001 - operational error
            print(f"오류: {exc}", file=sys.stderr)
            if started and args.json:
                emit({"v": 1, "type": "watch.error", "at": datetime.now(timezone.utc).isoformat(),
                      "run_id": run_id, "session_id": app.session_id, "error": str(exc)})
            return 1
        finally:
            await app.stop()
        if started:
            emit({"v": 1, "type": "watch.stopped", "at": datetime.now(timezone.utc).isoformat(),
                  "run_id": run_id, "session_id": app.session_id})
        return 0


async def _run_serve() -> None:
    from vlm_agents_core.runtime import AgentRuntime
    from vlm_agents_server.http_server import HttpServer
    from vlm_agents_core.config import load_config
    cfg = load_config(None)
    camera_source = os.getenv("VLM_AGENTS_CAMERA", "") or getattr(cfg, "camera", "")
    runtime = AgentRuntime(camera_source=camera_source or "test")
    await runtime.start()
    server = HttpServer(host="127.0.0.1", port=8767, runtime=runtime)
    await server.start()
    print("Server running at http://127.0.0.1:8767")
    try:
        await aio.Event().wait()
    except asyncio.CancelledError:
        pass
    finally:
        await server.stop()
        await runtime.shutdown()


async def _run_status_cli() -> int:
    from vlm_agents_sdk import MuseClient
    import json
    base_url = os.getenv("VLM_AGENTS_SERVER_URL", "http://127.0.0.1:8767")
    client = MuseClient(base_url)
    try:
        status = await client.status()
        print(json.dumps(status, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1
    finally:
        await client.http.aclose()


async def _run_stop_cli() -> int:
    from vlm_agents_sdk import MuseClient
    base_url = os.getenv("VLM_AGENTS_SERVER_URL", "http://127.0.0.1:8767")
    client = MuseClient(base_url)
    try:
        res = await client.stop_watch()
        print(json.dumps(res, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1
    finally:
        await client.http.aclose()


async def _run_shutdown_cli() -> int:
    # Minimal shutdown: attempt to stop server via client if supported, otherwise no-op
    from vlm_agents_sdk import MuseClient
    base_url = os.getenv("VLM_AGENTS_SERVER_URL", "http://127.0.0.1:8767")
    client = MuseClient(base_url)
    try:
        # Best effort: stop watch then report
        try:
            await client.stop_watch()
        except Exception:
            pass
        print("shutdown requested")
        return 0
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1
    finally:
        await client.http.aclose()


async def _run_dashboard_cli() -> int:
    # Dashboard connects to existing server; for now show status
    return await _run_status_cli()


async def _run_run_cli(argv: list[str]) -> int:
    # Run command is forwarded to server watch; minimal stub
    print("run command: use server watch API")
    return 0


def _run_mcp(argv: list[str] | None = None) -> None:
    import argparse
    import re

    from vlm_agents_core.mcp import MCPServer, serve_stdio

    parser = argparse.ArgumentParser(prog="vlm-agents mcp")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--session", help="32-hex session to scope all tools to")
    group.add_argument("--all-sessions", action="store_true",
                       help="explicitly read the whole ledger (local user only)")
    try:
        args = parser.parse_args(list(argv) if argv is not None else sys.argv[2:])
    except SystemExit as exc:
        raise SystemExit(exc.code if isinstance(exc.code, int) else 2) from exc
    if args.all_sessions:
        session_id = None
    else:
        if not re.fullmatch(r"[0-9a-f]{32}", args.session or ""):
            raise SystemExit("오류: --session은 소문자 16진수 32자여야 합니다.")
        session_id = args.session
    cfg = load_config(None)
    cfg.home.mkdir(parents=True, exist_ok=True)
    aio.run(serve_stdio(MCPServer(EventLedger(cfg.home / "events.db"),
                                  session_id=session_id)))


def run() -> None:
    action = _argv_action(sys.argv)
    if action == "help":
        print(HELP)
        return
    if action == "mcp":
        _run_mcp(sys.argv[2:])
        return
    if action == "doctor":
        raise SystemExit(aio.run(_run_doctor_cli()))
    if action == "watch":
        raise SystemExit(aio.run(_run_watch_cli(sys.argv[2:])))
    if action == "serve":
        try:
            aio.run(_run_serve())
        except KeyboardInterrupt:
            pass
        return
    if action == "dashboard":
        raise SystemExit(aio.run(_run_dashboard_cli()))
        return
    if action == "status":
        raise SystemExit(aio.run(_run_status_cli()))
        return
    if action == "stop":
        raise SystemExit(aio.run(_run_stop_cli()))
        return
    if action == "shutdown":
        raise SystemExit(aio.run(_run_shutdown_cli()))
        return
    if action == "run":
        raise SystemExit(aio.run(_run_run_cli(sys.argv[2:])))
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
        app, http, cfg = _build_app()
        startup_error = ""
        try:
            if cfg.url:
                try:
                    await app.command("/connect " + cfg.url)
                except Exception as exc:  # noqa: BLE001
                    startup_error = error_text(exc)
            ui = VlmAgentsApp(app)
            ui.startup_error = startup_error
            await ui.run_async()
        finally:
            await app.stop()
            await http.aclose()

    try:
        aio.run(_launch())
    except KeyboardInterrupt:
        pass
    except ValueError as exc:
        raise SystemExit(error_text(exc)) from exc