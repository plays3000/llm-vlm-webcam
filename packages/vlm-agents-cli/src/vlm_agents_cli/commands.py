"""Single command registry: help, palette, autocomplete and dispatch share it."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CommandSpec:
    name: str
    group: str
    usage: str
    summary: str
    aliases: tuple[str, ...] = ()


COMMANDS: tuple[CommandSpec, ...] = (
    CommandSpec("/connect", "연결", "/connect local 또는 URL", "서버 연결 (기본 127.0.0.1:8000/v1)"),
    CommandSpec("/doctor", "연결", "/doctor", "연결·키·모델·FFmpeg 진단 (영상 전송 없음)"),
    CommandSpec("/status", "연결", "/status", "현재 연결·감시 상태"),
    CommandSpec("/models", "모델", "/models", "모델 목록 갱신"),
    CommandSpec("/model", "모델", "/model [ID]", "모델 선택 (인자 없으면 다이얼로그)"),
    CommandSpec("/reasoning", "모델", "/reasoning [단계]",
                "다음 대화의 추론 단계 선택", ("/reasinging", "/thinking")),
    CommandSpec("/camera", "입력", "/camera list | /camera test",
                "장치 나열 또는 한 프레임 디코드 시험"),
    CommandSpec("/image", "입력", "/image 경로", "사진 한 장 분석"),
    CommandSpec("/rule", "감시", "/rule [조건]", "감지 조건 저장만"),
    CommandSpec("/detect", "감시", "/detect [조건]", "감지할 이벤트 입력 후 감시 시작"),
    CommandSpec("/watch", "감시", "/watch", "저장된 규칙으로 감시 시작"),
    CommandSpec("/events", "감시", "/events", "현재 세션 이벤트 (최대 10건)"),
    CommandSpec("/stop", "감시", "/stop", "감시만 중지 (미리보기·질문 유지)"),
    CommandSpec("/shell", "셸", "/shell <명령>", "직접 셸 실행 (승인 없음)"),
    CommandSpec("/jobs", "셸", "/jobs", "셸 작업 목록"),
    CommandSpec("/output", "셸", "/output <id>", "셸 작업 출력"),
    CommandSpec("/kill", "셸", "/kill <id>", "셸 작업 종료"),
    CommandSpec("/agent", "대화", "/agent 질문", "읽기 전용 도구로 질의 (기본) /agent --workspace 질문으로 쓰기 허용"),
    CommandSpec("/sessions", "대화", "/sessions", "세션 목록 (다이얼로그)"),
    CommandSpec("/clear", "대화", "/clear", "채팅 기록만 비우기"),
    CommandSpec("/cancel", "대화", "/cancel", "현재 대화·도구 턴만 취소 (감시는 /stop)"),
    CommandSpec("/mcp", "연동", "/mcp", "범위 지정 읽기 전용 MCP 도구 상태"),
    CommandSpec("/terminal", "도움", "/terminal", "대화형 PTY 터미널 (F3, POSIX 전용)"),
    CommandSpec("/help", "도움", "/help [검색어]", "검색 가능한 도움말 (F1)"),
    CommandSpec("/quit", "도움", "/quit", "종료 (대기열 비우고 프로세스 회수)", ("/exit",)),
)

BY_NAME = {key: item for item in COMMANDS for key in (item.name, *item.aliases)}


def split_command(line: str) -> tuple[str, str]:
    parts = line.strip().split(maxsplit=1)
    if not parts:
        return "", ""
    token = parts[0].lower()
    spec = BY_NAME.get(token)
    return (spec.name if spec else token), (parts[1] if len(parts) == 2 else "")


def matching_commands(query: str) -> list[CommandSpec]:
    query = query.strip().lower()
    if not query:
        return list(COMMANDS)
    return [c for c in COMMANDS
            if query in c.name.lower() or query in c.summary.lower()
            or query in c.group.lower() or any(query in a.lower() for a in c.aliases)]


def render_help(query: str = "") -> str:
    selected = matching_commands(query)
    if not selected:
        return f"'{query}'에 대한 명령이 없습니다. /help로 전체 목록을 보세요."
    lines = []
    group = None
    for spec in selected:
        if spec.group != group:
            group = spec.group
            lines.append(f"\n[{group}]")
        aliases = f" (별칭: {', '.join(spec.aliases)})" if spec.aliases else ""
        lines.append(f"  {spec.usage}{aliases} — {spec.summary}")
    return "\n".join(lines).strip()


def completion_words() -> list[str]:
    return [key for item in COMMANDS for key in (item.name, *item.aliases)]


HELP = render_help()