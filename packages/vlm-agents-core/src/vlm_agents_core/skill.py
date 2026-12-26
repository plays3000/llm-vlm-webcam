"""SKILL.md loader: YAML frontmatter (name/description) + markdown body."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    body: str
    path: Path


def _frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    meta: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, text[end + 4:].lstrip("\n")


def load_skill(path: Path | str) -> Skill:
    path = Path(path)
    meta, body = _frontmatter(path.read_text(encoding="utf-8"))
    return Skill(name=meta.get("name", path.stem), description=meta.get("description", ""),
                 body=body, path=path)


def discover_skills(directory: Path | str) -> list[Skill]:
    directory = Path(directory)
    if not directory.is_dir():
        return []
    return [load_skill(p) for p in sorted(directory.glob("*/SKILL.md")) if p.is_file()] + \
           [load_skill(p) for p in sorted(directory.glob("SKILL.md")) if p.is_file()]