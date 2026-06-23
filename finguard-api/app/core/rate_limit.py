"""
Simple in-process rate limiter using Redis sliding window.

Usage in a route:
    @router.post("/login")
    async def login(request: Request, ...):
        await check_rate_limit(request, "login", limit=5, window_seconds=60)
"""

from __future__ import annotations

import time

import structlog
from fastapi import Request

from app.core.exceptions import RateLimitException

log = structlog.get_logger(__name__)

# Redis client is optional — degrades gracefully to no-op if unavailable
_redis_client = None


def _get_redis():  # type: ignore[return]
    global _redis_client
    if _redis_client is None:
        try:
            import redis.asyncio as aioredis
            from app.config import get_settings
            _redis_client = aioredis.from_url(get_settings().redis_url, decode_responses=True)
        except Exception:
            pass
    return _redis_client


def _client_key(request: Request, namespace: str) -> str:
    forwarded_for = request.headers.get("X-Forwarded-For")
    ip = forwarded_for.split(",")[0].strip() if forwarded_for else (
        request.client.host if request.client else "unknown"
    )
    return f"rl:{namespace}:{ip}"


async def check_rate_limit(
    request: Request,
    namespace: str,
    limit: int = 60,
    window_seconds: int = 60,
) -> None:
    """
    Sliding-window rate limiter.
    Raises RateLimitException when the caller exceeds *limit* requests
    within *window_seconds*.

    Silently passes if Redis is unavailable (fail-open by design).
    """
    redis = _get_redis()
    if redis is None:
        return  # fail-open: no Redis → no rate limiting

    key = _client_key(request, namespace)
    now = time.time()
    window_start = now - window_seconds

    try:
        pipe = redis.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)       # remove old entries
        pipe.zadd(key, {str(now): now})                   # add current request
        pipe.zcard(key)                                   # count in window
        pipe.expire(key, window_seconds + 1)              # TTL cleanup
        results = await pipe.execute()

        request_count: int = results[2]
        if request_count > limit:
            log.warning("rate_limit_exceeded", key=key, count=request_count, limit=limit)
            raise RateLimitException(
                f"Too many requests. Limit: {limit} per {window_seconds}s."
            )
    except RateLimitException:
        raise
    except Exception as exc:
        log.warning("rate_limit_redis_error", error=str(exc))
        # fail-open
