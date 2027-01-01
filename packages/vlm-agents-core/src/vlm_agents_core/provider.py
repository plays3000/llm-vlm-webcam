"""Radiance (OpenAI-compatible) provider: models, chat (tools/stream), LAMP frame/ask/end."""
from __future__ import annotations

import asyncio as aio
import json
import os
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

import httpx

from vlm_agents_protocol import (
    ChatRequest,
    LampAskRequest,
    LampAskResult,
    LampFrameRequest,
    LampStats,
    ModelInfo,
)


def normalize_endpoint(url: str) -> str:
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username is not None or u.query or u.fragment:
        raise ValueError("인증 정보나 쿼리가 없는 HTTP(S) 주소를 입력하세요.")
    base = url.rstrip("/")
    return base if base.endswith("/v1") else base + "/v1"


class RadianceProvider:
    def __init__(self, http: httpx.AsyncClient, api_key: str = "") -> None:
        self.http = http
        self.api_key = api_key
        self.url = ""
        self.model = ""
        self.ids: list[str] = []
        self.lamp = False
        self.fps = 2
        self._bound = ""
        self._lock = aio.Lock()

    @property
    def header(self) -> dict[str, str]:
        return {"Authorization": "Bearer " + self.api_key} if self.api_key else {}

    async def connect(self, url: str, model: str = "") -> list[ModelInfo]:
        dest = normalize_endpoint(url)
        if self.api_key and self._bound and dest != self._bound:
            raise ValueError("키는 첫 서버에만 사용합니다. 다른 서버는 환경 변수를 변경하고 다시 실행하세요.")
        if self.api_key and not self._bound:
            trusted = os.environ.get("RADIANCE_URL", "")
            loopback = dest.startswith(("http://127.", "http://localhost", "http://[::1]"))
            if not loopback and not (trusted and normalize_endpoint(trusted) == dest):
                raise ValueError(
                    f"신뢰되지 않은 목적지입니다: {dest}. 키를 보내려면 RADIANCE_URL로 "
                    "명시적으로 지정하거나 루프백 주소로 연결하세요.")
        r = await self.http.get(dest + "/models", headers=self.header, timeout=10)
        payload = r.raise_for_status().json()
        ids = [x["id"] for x in payload.get("data", []) if x.get("id")]
        if not ids:
            raise ValueError("서버에 등록된 모델이 없습니다.")
        previous = self.model if dest == self.url else ""
        if self.api_key:
            self._bound = dest
        self.url, self.ids = dest, ids
        self.lamp = bool(payload.get("lamp"))
        self.chat = bool(payload.get("chat"))
        self.fps = int(payload.get("fps") or 2)
        if model and model not in ids:
            raise ValueError(f"모델 {model}이(가) 서버 목록에 없습니다: {', '.join(ids)}")
        target = model or (previous if previous in ids else "")
        if target:
            self.model = target
        else:
            matches = [x for x in ids if "muse" in x.lower() or "glimmer" in x.lower()]
            self.model = matches[0] if len(matches) == 1 else ""
        return [ModelInfo(id=i, lamp=self.lamp, chat=self.chat, fps=self.fps) for i in ids]

    async def chat(self, req: ChatRequest) -> str:
        async with self._lock:
            return await self._chat_locked(req)

    async def chat_message(self, req: ChatRequest) -> dict:
        """Non-streaming request preserving content and tool_calls (for /agent)."""
        payload: dict = {
            "model": req.model or self.model,
            "messages": req.messages,
            "stream": False,
            "max_tokens": req.max_tokens,
        }
        if req.reasoning_effort:
            payload["reasoning_effort"] = req.reasoning_effort
        if req.tools is not None:
            payload["tools"] = req.tools
            payload["parallel_tool_calls"] = False
        if req.tool_choice is not None:
            payload["tool_choice"] = req.tool_choice
        async with self._lock:
            async with self.http.stream("POST", self.url + "/chat/completions",
                                        headers=self.header, json=payload) as r:
                r.raise_for_status()
                data = json.loads(await r.aread())
            message = data["choices"][0]["message"]
            return {"role": message.get("role", "assistant"),
                    "content": message.get("content") or "",
                    "tool_calls": message.get("tool_calls") or []}

    async def _chat_locked(self, req: ChatRequest) -> str:
        payload: dict = {
            "model": req.model or self.model,
            "messages": req.messages,
            "stream": req.stream,
            "max_tokens": req.max_tokens,
        }
        if req.reasoning_effort:
            payload["reasoning_effort"] = req.reasoning_effort
        if req.tools is not None:
            payload["tools"] = req.tools
            payload["parallel_tool_calls"] = False
        if req.tool_choice is not None:
            payload["tool_choice"] = req.tool_choice
        async with self.http.stream("POST", self.url + "/chat/completions",
                                    headers=self.header, json=payload) as r:
            r.raise_for_status()
            if "text/event-stream" in r.headers.get("content-type", ""):
                chunks: list[str] = []
                async for line in r.aiter_lines():
                    line = line.strip()
                    if not line or line.startswith(":"):
                        continue
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    if not data:
                        continue
                    try:
                        obj = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if "error" in obj:
                        raise ValueError("스트리밍 오류")
                    for c in obj.get("choices") or []:
                        chunks.append(c.get("delta", {}).get("content") or "")
                result = "".join(chunks)
            else:
                result = json.loads(await r.aread())["choices"][0]["message"]["content"]
        if not result:
            raise ValueError("빈 응답입니다. 모델 설정과 출력 토큰 한도를 확인하세요.")
        return result

    async def stream_chat(self, req: ChatRequest) -> AsyncIterator[str]:
        """Yield text deltas; caller prints. Uses the same lock as chat()."""
        async with self._lock:
            payload = {
                "model": req.model or self.model,
                "messages": req.messages,
                "stream": True,
                "max_tokens": req.max_tokens,
            }
            if req.reasoning_effort:
                payload["reasoning_effort"] = req.reasoning_effort
            async with self.http.stream("POST", self.url + "/chat/completions",
                                        headers=self.header, json=payload) as r:
                r.raise_for_status()
                if "text/event-stream" not in r.headers.get("content-type", ""):
                    yield json.loads(await r.aread())["choices"][0]["message"]["content"]
                    return
                async for line in r.aiter_lines():
                    line = line.strip()
                    if not line or line.startswith(":"):
                        continue
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    if not data:
                        continue
                    try:
                        obj = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if "error" in obj:
                        raise ValueError("스트리밍 오류")
                    for c in obj.get("choices") or []:
                        text = c.get("delta", {}).get("content") or ""
                        if text:
                            yield text

    # --- LAMP (single global session on the server; 409 while an answer runs) ---
    async def lamp_frame(self, req: LampFrameRequest) -> LampStats:
        r = await self.http.post(self.url + "/lamp/frame", headers=self.header,
                                 json={"session": req.session, "jpeg": req.jpeg}, timeout=240)
        r.raise_for_status()
        return LampStats.from_dict(r.json().get("stats"))

    async def lamp_ask(self, req: LampAskRequest) -> LampAskResult:
        body: dict = {"session": req.session, "question": req.question}
        if req.max_tokens:
            body["max_tokens"] = req.max_tokens
        r = await self.http.post(self.url + "/lamp/ask", headers=self.header, json=body, timeout=240)
        r.raise_for_status()
        data = r.json()
        return LampAskResult(answer=data.get("answer", ""), finish_reason=data.get("finish_reason", "stop"),
                             stats=data.get("stats", {}))

    async def lamp_end(self, session: str) -> None:
        r = await self.http.post(self.url + "/lamp/end", headers=self.header,
                                 json={"session": session}, timeout=30)
        r.raise_for_status()