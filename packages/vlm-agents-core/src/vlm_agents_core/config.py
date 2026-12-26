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
    home: Path = field(default_factory=lambda: Path.home() / ".local" / "share" / "vlm-agents")

    @classmethod
    def from_env(cls, env: dict[str, str]) -> "Config":
        return cls(
            url=env.get("RADIANCE_URL", ""),
            model=env.get("VLM_AGENTS_MODEL", ""),
            api_key=env.get("RADIANCE_API_KEY", ""),
            camera=env.get("VLM_AGENTS_CAMERA", ""),
            ntfy_url=env.get("NTFY_URL", ""),
            ntfy_token=env.get("NTFY_TOKEN", ""),
            home=Path(env.get("VLM_AGENTS_HOME", str(Path.home() / ".local" / "share" / "vlm-agents"))),
        )


def load_config(path: Path | None, env: dict[str, str] | None = None) -> Config:
    env = dict(os.environ) if env is None else env
    cfg = Config.from_env(env)
    if path is not None and Path(path).is_file():
        data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
        server = data.get("server", {})
        notify = data.get("notify", {})
        cfg = Config(
            url=env.get("RADIANCE_URL") or server.get("url", ""),
            model=env.get("VLM_AGENTS_MODEL") or server.get("model", ""),
            api_key=env.get("RADIANCE_API_KEY", ""),
            camera=env.get("VLM_AGENTS_CAMERA") or server.get("camera", ""),
            ntfy_url=env.get("NTFY_URL") or notify.get("ntfy_url", ""),
            ntfy_token=env.get("NTFY_TOKEN") or notify.get("ntfy_token", ""),
            home=Path(env.get("VLM_AGENTS_HOME", str(Path.home() / ".local" / "share" / "vlm-agents"))),
        )
    return cfg