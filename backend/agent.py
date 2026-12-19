"""Session-scoped yield investigations. Credentials never enter the analysis payload."""
import asyncio
import os
import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

router = APIRouter(prefix="/api/agent")
SESSION_TTL = 1800
MAX_SESSIONS = 12
MAX_DIES = 600_000


@dataclass
class Session:
    source: str
    wafers: dict[str, dict]
    expires: float
    size: int
    demo: bool


class SessionStore:
    def __init__(self):
        self.entries: OrderedDict[str, Session] = OrderedDict()
        self.lock = Lock()

    def create(self, result, demo):
        token = secrets.token_urlsafe(32)
        wafers = {w["wafer_id"]: w for w in result["wafers"]}
        size = sum(len(w["dies"]) for w in wafers.values())
        with self.lock:
            self.prune()
            while self.entries and (len(self.entries) >= MAX_SESSIONS or
                                    sum(s.size for s in self.entries.values()) + size > MAX_DIES):
                self.entries.popitem(last=False)
            self.entries[token] = Session(result["source"], wafers, time.monotonic() + SESSION_TTL, size, demo)
        return token

    def prune(self):
        while self.entries and next(iter(self.entries.values())).expires <= time.monotonic():
            self.entries.popitem(last=False)

    def get(self, token):
        with self.lock:
            self.prune()
            if token not in self.entries:
                raise HTTPException(410, "분석 세션이 만료되었습니다. 데이터를 다시 불러오세요.")
            return self.entries[token]


sessions = SessionStore()


@router.get("/status")
def status():
    local = os.getenv("AGENT_PROVIDER", "openai") == "local"
    return {"provider": "local" if local else "openai",
            "model": os.getenv("LOCAL_MODEL", "qwen") if local else os.getenv("OPENAI_MODEL", "gpt-5.4-mini"),
            "enabled": local or bool(os.getenv("OPENAI_API_KEY", "").strip())}


def attach_session(result, *, demo=False):
    config = status()
    result["agent"] = {**config, "session_id": sessions.create(result, demo) if config["enabled"] else None}
    return result


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    session_id: str = Field(min_length=1, max_length=100)
    wafer_id: str = Field(min_length=1, max_length=256)
    question: str = Field(min_length=1, max_length=1200)


class AgentError(Exception):
    pass


async def completion(messages, **options):
    config = status()
    local = config["provider"] == "local"
    headers = {} if local else {"Authorization": "Bearer " + os.environ["OPENAI_API_KEY"].strip()}
    endpoint = "http://127.0.0.1:8089" if local else "https://api.openai.com"
    limits = {"max_tokens": 900, "temperature": 0} if local else {"max_completion_tokens": 1400, "store": False}
    if not local and config["model"].startswith("gpt-5.4"):
        limits["reasoning_effort"] = "none"
    try:
        async with httpx.AsyncClient(timeout=55, trust_env=False) as client:
            response = await client.post(endpoint + "/v1/chat/completions", headers=headers,
                                         json={"model": config["model"], "messages": messages, **limits, **options})
            response.raise_for_status()
            choice = response.json()["choices"][0]
            if choice.get("finish_reason") in ("length", "content_filter"):
                raise AgentError("모델이 응답을 완료하지 못했습니다. 질문 범위를 좁혀 다시 시도하세요.")
            message = choice["message"]
            if not isinstance(message, dict):
                raise ValueError()
            return message
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (401, 403):
            raise AgentError("모델 인증 실패 · 서버의 키와 모델 권한을 확인하세요.") from None
        if exc.response.status_code == 429:
            raise AgentError("모델 사용 한도에 도달했습니다. 잠시 후 다시 시도하세요.") from None
        raise AgentError("모델 요청이 거절되었습니다. 서버의 모델 설정을 확인하세요.") from None
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise AgentError("모델 연결 또는 응답 오류 · 서버 설정을 확인하고 다시 시도하세요.") from None


@router.post("/investigate")
async def investigate(body: Question):
    if not status()["enabled"]:
        raise HTTPException(503, "AI 미설정 · 서버에 OPENAI_API_KEY가 필요합니다.")
    session = sessions.get(body.session_id)
    if body.wafer_id not in session.wafers:
        raise HTTPException(422, "현재 파일에 없는 웨이퍼입니다.")
    messages = [{"role": "system", "content": "한국어로 조사 계획만 간단히 제안하세요. 수치나 원인을 추정하지 마세요."},
                {"role": "user", "content": body.question}]
    try:
        async with asyncio.timeout(60):
            message = await completion(messages)
            if not message.get("content"):
                raise AgentError("빈 응답입니다. 다시 시도하세요.")
            return {"answer": message["content"]}
    except (AgentError, TimeoutError) as exc:
        raise HTTPException(502, str(exc) or "모델 응답 시간이 초과되었습니다.") from None
