"""Model-facing shell tools (OpenCode shell plugin analogue). Read-only list/output,
write-gated shell/shell_stop. Session is bound at registration, never model-chosen."""
from __future__ import annotations

from pathlib import Path

from .shell import ShellManager, ShellRequest
from .tool import ToolRegistry

SHELL_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {"type": "string", "minLength": 1},
        "workdir": {"type": "string"},
        "timeout": {"type": "integer", "minimum": 0},
        "background": {"type": "boolean"},
    },
    "required": ["command"],
    "additionalProperties": False,
}


def register_shell_tools(registry: ToolRegistry, manager: ShellManager,
                         session_id: str, cwd: Path) -> None:
    async def shell(args: dict) -> str:
        info = await manager.start(session_id, ShellRequest(
            command=args["command"],
            workdir=Path(args.get("workdir", str(cwd))).resolve(),
            timeout=args.get("timeout"),
            background=bool(args.get("background", False))))
        return f"{info.id} · {info.status} · exit={info.exit_code}"

    async def shell_list(args: dict) -> list:
        return [{"id": j.id, "status": j.status, "command": j.command}
                for j in manager.list_jobs(session_id)]

    async def shell_output(args: dict) -> dict:
        page = manager.output(session_id, args["job_id"], cursor=args.get("cursor", 0),
                              limit=args.get("limit", 65536))
        return {"output": page.output, "cursor": page.cursor, "size": page.size,
                "truncated": page.truncated}

    async def shell_stop(args: dict) -> str:
        info = await manager.stop(session_id, args["job_id"])
        return f"{info.id} · {info.status}"

    registry.register("shell", shell, description="Run a local shell command (approval required).",
                      write=True, parameters=SHELL_SCHEMA)
    registry.register("shell_list", shell_list, description="List this session's shell jobs.",
                      parameters={"type": "object", "properties": {}, "required": [],
                                  "additionalProperties": False})
    registry.register("shell_output", shell_output, description="Read stored output for a job.",
                      parameters={"type": "object", "properties": {
                          "job_id": {"type": "string"}, "cursor": {"type": "integer"},
                          "limit": {"type": "integer"}}, "required": ["job_id"],
                          "additionalProperties": False})
    registry.register("shell_stop", shell_stop, description="Stop a shell job.",
                      write=True,
                      parameters={"type": "object", "properties": {
                          "job_id": {"type": "string"}}, "required": ["job_id"],
                          "additionalProperties": False})