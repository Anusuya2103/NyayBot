"""
Production-grade Rate Limiting Middleware for NyayBot.

Architecture:
  ┌─────────────────────────────────────────────────┐
  │              Request Pipeline                    │
  ├─────────────────────────────────────────────────┤
  │  1. RequestIDMiddleware     (adds X-Request-ID) │
  │  2. CORSMiddleware          (handles preflight)  │
  │  3. RateLimitMiddleware     (THIS — rate check)  │
  │  4. Auth / Router handlers  (business logic)     │
  └─────────────────────────────────────────────────┘

Why this order matters:
  - CORS must run FIRST so preflight OPTIONS requests are answered before
    any rate-limit check (otherwise legitimate cross-origin requests fail).
  - Rate limiting runs AFTER CORS but BEFORE authentication so that
    unauthenticated attackers cannot exhaust auth resources.
  - If rate limiting ran AFTER auth, a flood of requests with valid tokens
    would still hit the database / LLM — defeating the purpose.

Storage back-ends (auto-selected):
  1. Redis (preferred) — atomic INCR + EXPIRE via cache_service.
  2. In-memory (fallback) — thread-safe defaultdict with periodic cleanup.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Dict, Optional, Set, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp

from app.config.config import get_settings
from app.services.cache_service import CacheService

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────
#  Excluded paths — these never count toward rate limits
# ──────────────────────────────────────────────────────────────────────
EXCLUDED_PATHS: Set[str] = {
    "/docs",
    "/redoc",
    "/openapi.json",
    "/health",
    "/health/readiness",
    "/health/liveness",
}

# Prefix-based exclusions (e.g. /docs/foo if FastAPI ever nests them)
EXCLUDED_PREFIXES: Tuple[str, ...] = (
    "/docs",
    "/redoc",
    "/openapi.json",
    "/health",
)


def _should_exclude(path: str) -> bool:
    """Return True if *path* should bypass rate limiting entirely."""
    if path in EXCLUDED_PATHS:
        return True
    return path.startswith(EXCLUDED_PREFIXES)


# ──────────────────────────────────────────────────────────────────────
#  In-memory sliding-window store (fallback when Redis is unavailable)
# ──────────────────────────────────────────────────────────────────────
class _InMemoryStore:
    """Thread-safe in-memory rate-limit store with periodic GC."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        # key -> (count, window_start_timestamp)
        self._buckets: Dict[str, Tuple[int, float]] = {}
        self._cleanup_task: Optional[asyncio.Task[None]] = None

    async def start_cleanup(self, interval: int = 300) -> None:
        """Periodically purge expired entries to prevent memory leaks."""
        if self._cleanup_task is not None:
            return

        async def _cleanup() -> None:
            while True:
                await asyncio.sleep(interval)
                now = time.time()
                async with self._lock:
                    expired = [
                        k for k, (_, ts) in self._buckets.items()
                        if now - ts > 3600  # purge entries older than 1 h
                    ]
                    for k in expired:
                        del self._buckets[k]
                    if expired:
                        logger.debug("Purged %d expired rate-limit buckets", len(expired))

        self._cleanup_task = asyncio.create_task(_cleanup())

    async def stop_cleanup(self) -> None:
        if self._cleanup_task is not None:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None

    async def check(self, key: str, limit: int, window: int) -> Tuple[bool, int]:
        """
        Atomically check & increment the bucket for *key*.

        Returns (is_allowed, retry_after_seconds).
        """
        now = time.time()
        async with self._lock:
            if key not in self._buckets:
                self._buckets[key] = (1, now)
                return True, 0

            count, start = self._buckets[key]

            # Window expired — reset
            if now - start > window:
                self._buckets[key] = (1, now)
                return True, 0

            if count >= limit:
                retry_after = int(window - (now - start)) + 1
                return False, retry_after

            self._buckets[key] = (count + 1, start)
            return True, 0


# Singleton in-memory store (shared across reloads in debug mode)
_in_memory_store = _InMemoryStore()

# Global reference to the rate limiter instance (set during middleware init)
_rate_limiter_instance: Optional[RateLimitMiddleware] = None


# ──────────────────────────────────────────────────────────────────────
#  Middleware
# ──────────────────────────────────────────────────────────────────────
class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Sliding-window rate limiter.

    Reads configuration from ``Settings`` at startup.  Uses Redis when
    ``cache_service`` is available, otherwise falls back to an in-memory
    store with automatic garbage collection.
    """

    def __init__(
        self,
        app: ASGIApp,
        cache_service: Optional[CacheService] = None,
    ) -> None:
        super().__init__(app)
        # cache_service may be passed explicitly OR resolved from app.state at runtime
        self._cache_service = cache_service
        self._in_memory = _in_memory_store
        # Store a reference to this instance globally so the lifespan can
        # call start() / stop() for background task management.
        global _rate_limiter_instance
        _rate_limiter_instance = self

        # Load settings once at startup
        settings = get_settings()
        self._enabled: bool = settings.RATE_LIMIT_ENABLED

        # General endpoint limits
        self._default_limit: int = settings.RATE_LIMIT_REQUESTS
        self._default_window: int = settings.RATE_LIMIT_WINDOW

        # Stricter limits for authentication endpoints
        self._auth_limit: int = settings.RATE_LIMIT_AUTH_REQUESTS
        self._auth_window: int = settings.RATE_LIMIT_AUTH_WINDOW

        logger.info(
            "RateLimitMiddleware initialized "
            "(enabled=%s, default=%d/%ds, auth=%d/%ds)",
            self._enabled,
            self._default_limit,
            self._default_window,
            self._auth_limit,
            self._auth_window,
        )

    # ── Lifecycle hooks ──────────────────────────────────────────────

    async def start(self) -> None:
        """Start background tasks (called from lifespan)."""
        await self._in_memory.start_cleanup()

    async def stop(self) -> None:
        """Stop background tasks (called from lifespan)."""
        await self._in_memory.stop_cleanup()

    # ── Dispatch ─────────────────────────────────────────────────────

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        # 1. Bypass if rate limiting is disabled globally
        if not self._enabled:
            return await call_next(request)

        # 2. Bypass excluded paths (docs, health, etc.)
        if _should_exclude(request.url.path):
            return await call_next(request)

        # 3. Build a unique rate-limit key
        key = self._build_key(request)

        # 4. Determine the limit & window for this endpoint
        limit, window = self._get_limits(request.url.path)

        # 5. Check & increment
        try:
            if self._cache_service is not None and self._cache_service.redis_client is not None:
                allowed, retry_after = await self._check_redis(key, limit, window)
            else:
                allowed, retry_after = await self._in_memory.check(key, limit, window)
        except Exception:
            # If the store itself fails, let the request through rather
            # than blocking all traffic (fail-open).
            logger.exception("Rate-limit store error — allowing request")
            return await call_next(request)

        # 6. Block if over limit
        if not allowed:
            return self._build_blocked_response(retry_after, request)

        # 7. Proceed
        return await call_next(request)

    # ── Internals ────────────────────────────────────────────────────

    def _build_key(self, request: Request) -> str:
        """
        Create a unique key for the client.

        Priority:
          1. Authenticated user ID (if set by auth middleware)
          2. X-Forwarded-For (behind reverse proxy)
          3. X-Real-IP
          4. Direct client IP
        """
        user_id = getattr(request.state, "user_id", None)
        if user_id is not None:
            return f"rl:user:{user_id}"

        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            client_ip = forwarded.split(",")[0].strip()
        else:
            client_ip = request.headers.get("X-Real-IP") or request.client.host or "unknown"

        return f"rl:ip:{client_ip}"

    def _get_limits(self, path: str) -> Tuple[int, int]:
        """Return (max_requests, window_seconds) for the given path."""
        if path.startswith("/api/v1/auth"):
            return self._auth_limit, self._auth_window
        return self._default_limit, self._default_window

    async def _check_redis(self, key: str, limit: int, window: int) -> Tuple[bool, int]:
        """
        Sliding-window rate-limit check via Redis.

        Uses a sorted set where each request adds a member scored by the
        current timestamp.  Entries older than the window are purged, and
        the remaining cardinality is compared against the limit.

        Note:
          Because ``CacheService`` creates the Redis client with
          ``decode_responses=True``, scores from ``ZRANGE ... WITHSCORES``
          are returned as **strings** — we explicitly cast them to float.
        """
        redis = self._cache_service.redis_client
        now = time.time()
        window_start = now - window

        # Use a pipeline for atomicity (best-effort — see note above).
        pipe = redis.pipeline()
        pipe.zadd(key, {str(now): now})
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zcard(key)
        pipe.expire(key, window + 1)
        results = await pipe.execute()

        # results = [zadd_ret, zrem_ret, zcard_ret, expire_ret]
        count = results[2]  # zcard returns int regardless of decode_responses
        if count > limit:
            # Retrieve the oldest entry's score to compute retry-after
            oldest = await redis.zrange(key, 0, 0, withscores=True)
            if oldest:
                # oldest is [(member, score_str)]  (score is str due to decode_responses=True)
                oldest_score = float(oldest[0][1])
                retry_after = int(window - (now - oldest_score)) + 1
            else:
                retry_after = window
            return False, max(retry_after, 1)

        return True, 0

    def _build_blocked_response(self, retry_after: int, request: Request) -> JSONResponse:
        """
        Build a standardised 429 response.

        Logs the blocked request for observability / security auditing.
        """
        request_id = getattr(request.state, "request_id", "N/A")
        client_ip = self._build_key(request)

        logger.warning(
            "Rate limit exceeded | request_id=%s | client=%s | path=%s | retry_after=%ds",
            request_id,
            client_ip,
            request.url.path,
            retry_after,
        )

        return JSONResponse(
            status_code=429,
            content={
                "success": False,
                "message": "Too many requests",
                "retry_after": retry_after,
            },
            headers={
                "Retry-After": str(retry_after),
                "X-Request-ID": request_id,
                "X-RateLimit-Limit": str(self._default_limit),
                "X-RateLimit-Remaining": "0",
                "X-RateLimit-Reset": str(int(time.time()) + retry_after),
            },
        )