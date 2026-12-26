"""Config: TOML file + environment overrides (OpenCode config.ts analogue)."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Config:
    url: str = ""
    model: str = ""
    api_key: str = ""
    camera: str = ""
    ntfy_url: str = ""
    ntfy_token: str = ""
    reasoning_effort: str = "low"
    home: Path = field(default_factory=lambda: Path.home() / ".local" / "share" / "vlm-agents")

    @classmethod
    def from_env(cls, env: dict[str, str]) -> "Config":
        return cls(
            url=env.get("RADIANCE_URL", ""),
            model=env.get("VLM_AGENTS_MODEL", ""),
            api_key=_api_key(env),
            camera=env.get("VLM_AGENTS_CAMERA", ""),
            ntfy_url=env.get("NTFY_URL", ""),
            ntfy_token=env.get("NTFY_TOKEN", ""),
            reasoning_effort=env.get("VLM_AGENTS_REASONING_EFFORT", "low"),
            home=Path(env.get("VLM_AGENTS_HOME", str(Path.home() / ".local" / "share" / "vlm-agents"))),
        )


def find_config(start: Path | None = None) -> Path | None:
    """Walk up from cwd looking for vlm-agents.toml, then XDG config dir."""
    start = (start or Path.cwd()).resolve()
    for parent in [start, *start.parents]:
        candidate = parent / "vlm-agents.toml"
        if candidate.is_file():
            return candidate
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "vlm-agents" / "vlm-agents.toml"
    return xdg if xdg.is_file() else None


def _api_key(env: dict[str, str]) -> str:
    if env.get("RADIANCE_API_KEY"):
        return env["RADIANCE_API_KEY"]
    key_file = Path(env.get("RADIANCE_API_KEY_FILE", str(Path.home() / ".radiance_api_key")))
    try:
        return key_file.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def load_config(path: Path | None, env: dict[str, str] | None = None) -> Config:
    env = dict(os.environ) if env is None else env
    if path is None:
        path = find_config()
    cfg = Config.from_env(env)
    if not cfg.url:
        # Built-in default so `vlm-agents` connects without any config file.
        cfg = Config(url="http://127.0.0.1:8000/v1", model=cfg.model, api_key=cfg.api_key,
                     camera=cfg.camera, ntfy_url=cfg.ntfy_url, ntfy_token=cfg.ntfy_token,
                     reasoning_effort=cfg.reasoning_effort, home=cfg.home)
    if path is not None and Path(path).is_file():
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        server = data.get("server", {})
        notify = data.get("notify", {})
        # Field-by-field: environment beats file beats built-in defaults.
        cfg = Config(
            url=env.get("RADIANCE_URL") or server.get("url", "") or cfg.url,
            model=env.get("VLM_AGENTS_MODEL") or server.get("model", "") or cfg.model,
            api_key=_api_key(env),
            camera=env.get("VLM_AGENTS_CAMERA") or server.get("camera", "") or cfg.camera,
            ntfy_url=env.get("NTFY_URL") or notify.get("ntfy_url", "") or cfg.ntfy_url,
            ntfy_token=env.get("NTFY_TOKEN") or notify.get("ntfy_token", "") or cfg.ntfy_token,
            reasoning_effort=env.get("VLM_AGENTS_REASONING_EFFORT")
            or server.get("reasoning_effort", "") or cfg.reasoning_effort,
            home=Path(env.get("VLM_AGENTS_HOME", str(cfg.home))),
        )
    return cfg