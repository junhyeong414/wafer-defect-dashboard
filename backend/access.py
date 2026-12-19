"""Single-process classroom limits. No credentials in the response or model context."""
import hashlib
import os
import re
import secrets
import time
from collections import deque
from contextlib import contextmanager
from threading import Lock

from fastapi import HTTPException

# Standard text input/output USD per million tokens = micro-USD per token.
# Reserve a conservative 32k input allowance for the 24k-byte bounded request
# plus provider formatting. Never refund failed requests or retries.
PRICES = {"gpt-5.4-mini": (0.75, 4.50), "gpt-5.4": (2.50, 15)}
MAX_CONTEXT_BYTES = 24_000
MAX_OUTPUT = 900


def codes():
    values = [item.strip() for item in os.getenv("AGENT_ACCESS_CODES", "").split(",")]
    if len(values) > 50 or len(set(values)) != len(values) or not all(
            re.fullmatch(r"[A-Za-z0-9_-]{32,128}", value) and not value.startswith("sk-")
            and value != os.getenv("OPENAI_API_KEY", "").strip() for value in values):
        return []
    return values


def budget_cents():
    try:
        value = int(os.getenv("AGENT_DAILY_BUDGET_CENTS", "100"))
        return value if 0 < value <= 10000 else 0
    except ValueError:
        return 0


def settings():
    provider = os.getenv("AGENT_PROVIDER", "openai").strip()
    local = provider == "local"
    model = os.getenv("LOCAL_MODEL", "qwen") if local else os.getenv("OPENAI_MODEL", "gpt-5.4-mini")
    protected = not local or bool(os.getenv("AGENT_ACCESS_CODES", "").strip())
    enabled = (local and not os.getenv("RENDER")) or (
        provider == "openai" and model in PRICES and bool(budget_cents())
        and bool(os.getenv("OPENAI_API_KEY", "").strip()))
    return {"provider": "local" if local else "openai", "model": model if local or model in PRICES else None,
            "enabled": enabled and (not protected or bool(codes())), "access_required": protected}


def identity(authorization):
    if not settings()["access_required"]:
        return "local"
    prefix, _, token = (authorization or "").partition(" ")
    if prefix.lower() == "bearer" and token.isascii() and len(token) <= 128:
        for code in codes():
            if secrets.compare_digest(token, code):
                return hashlib.sha256(code.encode()).hexdigest()
    raise HTTPException(401, "개인 시연 코드를 확인하세요. OpenAI 키를 입력하지 마세요.")


class LimitError(Exception):
    pass


class Limits:
    def __init__(self):
        self.lock = Lock()
        self.active = set()
        self.calls = deque()
        self.spending = deque()

    @contextmanager
    def slot(self, owner):
        with self.lock:
            if owner in self.active or len(self.active) >= 2:
                raise LimitError("이미 조사가 진행 중이거나 서버가 사용 중입니다. 잠시 후 다시 시도하세요.")
            self.active.add(owner)
        try:
            yield
        finally:
            with self.lock:
                self.active.remove(owner)

    def reserve(self, owner, config):
        with self.lock:
            now = time.monotonic()
            while self.calls and self.calls[0][0] <= now - 3600:
                self.calls.popleft()
            while self.spending and self.spending[0][0] <= now - 86400:
                self.spending.popleft()
            if len(self.calls) >= 60:
                raise LimitError("서버의 시간당 모델 요청 한도에 도달했습니다.")
            if owner != "local" and sum(user == owner for _, user in self.calls) >= 20:
                raise LimitError("개인별 시간당 모델 요청 한도에 도달했습니다.")
            if config["provider"] == "openai":
                rate_in, rate_out = PRICES[config["model"]]
                cost = int(32_000 * rate_in + MAX_OUTPUT * rate_out)
                if sum(amount for _, amount in self.spending) + cost > budget_cents() * 10_000:
                    raise LimitError("서버의 24시간 시연 예산 한도에 도달했습니다.")
                self.spending.append((now, cost))
            self.calls.append((now, owner))


limits = Limits()
