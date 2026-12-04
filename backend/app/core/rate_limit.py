"""Rate limiting.

Redis-backed fixed window when `REDIS_URL` is set (correct across workers); otherwise an
in-process sliding window, which is per-worker — documented as a limitation in SECURITY.md.
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import settings

AUTH_PREFIXES = ("/api/v1/auth/login", "/api/v1/auth/register", "/api/v1/auth/forgot-password")
AI_PREFIXES = ("/api/v1/chat", "/api/v1/recipes/generate", "/api/v1/cooking/sessions")
VISION_PREFIXES = ("/api/v1/food-recognition",)


class _SlidingWindow:
    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def hit(self, key: str) -> tuple[bool, int, float]:
        now = time.monotonic()
        async with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= now - self.window:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1.0, bucket[0] + self.window - now)
                return False, 0, retry_after
            bucket.append(now)
            return True, self.limit - len(bucket), 0.0


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self._local: dict[int, _SlidingWindow] = {}
        self._redis: Redis | None = None
        if settings.redis_enabled:
            try:
                self._redis = Redis.from_url(settings.redis_url, decode_responses=True)
            except Exception:  # pragma: no cover - misconfigured redis must not crash boot
                self._redis = None

    def _group_and_limit(self, path: str) -> tuple[str, int]:
        if path.startswith(AUTH_PREFIXES):
            return "auth", settings.auth_rate_limit_per_minute
        if path.startswith(AI_PREFIXES):
            return "ai", settings.ai_rate_limit_per_minute
        if path.startswith(VISION_PREFIXES):
            return "vision", settings.vision_rate_limit_per_minute
        return "general", settings.rate_limit_per_minute

    async def _redis_check(self, key: str, limit: int) -> tuple[bool, int, float]:
        assert self._redis is not None
        window = int(time.time() // 60)
        redis_key = f"rl:{key}:{window}"
        count = await self._redis.incr(redis_key)
        if count == 1:
            await self._redis.expire(redis_key, 120)
        if count > limit:
            return False, 0, 60 - (time.time() % 60)
        return True, limit - int(count), 0.0

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if (
            not settings.rate_limit_enabled
            or request.method == "OPTIONS"
            or not request.url.path.startswith(settings.api_v1_prefix)
        ):
            return await call_next(request)

        group, limit = self._group_and_limit(request.url.path)
        client = request.client.host if request.client else "unknown"
        # Authenticated callers get their own bucket so one NAT does not starve others.
        auth_header = request.headers.get("authorization", "")
        identity = auth_header[-24:] if auth_header.startswith("Bearer ") else client
        key = f"{group}:{identity}"

        if self._redis is not None:
            try:
                allowed, remaining, retry_after = await self._redis_check(key, limit)
            except Exception:
                allowed, remaining, retry_after = True, limit, 0.0
        else:
            limiter = self._local.setdefault(limit, _SlidingWindow(limit))
            allowed, remaining, retry_after = await limiter.hit(key)

        if not allowed:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(int(retry_after) + 1)},
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Too many requests. Please slow down.",
                        "details": {"retry_after": int(retry_after) + 1},
                    }
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(max(remaining, 0))
        return response
