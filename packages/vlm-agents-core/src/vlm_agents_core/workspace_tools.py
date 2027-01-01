"""Workspace file tools for /agent --workspace mode."""
from __future__ import annotations
import os
import re
from pathlib import Path
from typing import Any

MAX_READ_LINES = 2000
MAX_READ_BYTES = 50 * 1024
MAX_GLOB = 100
MAX_GREP = 100

def _resolve(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    try:
        p.relative_to(root.resolve())
    except ValueError:
        raise ValueError("범위 밖 경로")
    # block hidden sensitive paths
    parts = p.parts
    if any(part.startswith(".git") or part.startswith(".env") for part in parts):
        raise ValueError("차단된 경로")
    if parts[-1].endswith((".db", ".sqlite")):
        raise ValueError("차단된 파일")
    return p

def glob_tool(root: Path):
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        pattern = args.get("pattern", "")
        subdir = args.get("subdir", "")
        limit = int(args.get("limit", MAX_GLOB))
        base = _resolve(root, subdir) if subdir else root
        if not base.is_dir():
            return {"paths": [], "truncated": False}
        matches = []
        for p in base.rglob(pattern):
            if p.is_file():
                rel = str(p.relative_to(root))
                matches.append(rel)
                if len(matches) >= limit:
                    break
        matches.sort()
        return {"paths": matches, "truncated": len(matches) == limit}
    return handler

def grep_tool(root: Path):
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        pattern = args.get("pattern", "")
        path = args.get("path", "")
        file_pattern = args.get("file_pattern", "*")
        limit = int(args.get("limit", MAX_GREP))
        base = _resolve(root, path) if path else root
        results = []
        regex = re.compile(pattern) if pattern else None
        for p in base.rglob(file_pattern):
            if not p.is_file():
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            lines = text.splitlines()
            for i, line in enumerate(lines, 1):
                if regex and regex.search(line):
                    results.append({
                        "path": str(p.relative_to(root)),
                        "line": i,
                        "context": line[:200]
                    })
                    if len(results) >= limit:
                        break
            if len(results) >= limit:
                break
        return {"matches": results, "truncated": len(results) == limit}
    return handler

def read_tool(root: Path):
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        rel = args.get("path", "")
        offset = int(args.get("offset", 1))
        limit = int(args.get("limit", 200))
        if limit > MAX_READ_LINES:
            limit = MAX_READ_LINES
        p = _resolve(root, rel)
        if not p.is_file():
            raise ValueError("파일 없음")
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise ValueError("바이너리 파일")
        lines = text.splitlines()
        start = max(offset - 1, 0)
        chunk = lines[start:start+limit]
        next_offset = start + len(chunk) + 1
        truncated = len(lines) > start + len(chunk)
        size = len(text.encode("utf-8"))
        if size > MAX_READ_BYTES:
            truncated = True
        return {
            "path": str(p.relative_to(root)),
            "offset": offset,
            "lines": chunk,
            "next_offset": next_offset if not truncated else None,
            "truncated": truncated
        }
    return handler

def edit_tool(root: Path):
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        rel = args.get("path", "")
        old = args.get("old_text", "")
        new = args.get("new_text", "")
        p = _resolve(root, rel)
        if not p.is_file():
            raise ValueError("파일 없음")
        text = p.read_text(encoding="utf-8")
        count = text.count(old)
        if count == 0:
            raise ValueError("일치 없음")
        if count > 1:
            raise ValueError("다중 일치")
        new_text = text.replace(old, new, 1)
        # write atomically
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(new_text, encoding="utf-8")
        os.replace(tmp, p)
        return {"path": str(p.relative_to(root)), "changed_lines": 1}
    return handler

def write_tool(root: Path):
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        rel = args.get("path", "")
        content = args.get("content", "")
        p = _resolve(root, rel)
        if p.exists():
            raise ValueError("기존 파일 덮어쓰기 금지")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"path": str(p.relative_to(root)), "bytes": len(content.encode("utf-8"))}
    return handler

def make_workspace_tools(root: Path):
    return {
        "glob": (glob_tool(root), "파일 목록 검색", False, {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
                "subdir": {"type": "string"},
                "limit": {"type": "integer"}
            },
            "required": ["pattern"]
        }),
        "grep": (grep_tool(root), "파일 내용 검색", False, {
            "type": "object",
            "properties": {
                "pattern": {"type": "string"},
                "path": {"type": "string"},
                "file_pattern": {"type": "string"},
                "limit": {"type": "integer"}
            },
            "required": ["pattern"]
        }),
        "read": (read_tool(root), "파일 읽기", False, {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "offset": {"type": "integer"},
                "limit": {"type": "integer"}
            },
            "required": ["path"]
        }),
        "edit": (edit_tool(root), "파일 편집", True, {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "old_text": {"type": "string"},
                "new_text": {"type": "string"}
            },
            "required": ["path", "old_text", "new_text"]
        }),
        "write": (write_tool(root), "새 파일 생성", True, {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"}
            },
            "required": ["path", "content"]
        }),
    }