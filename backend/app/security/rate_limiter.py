"""In-memory fixed-window rate limiter, keyed by client IP.

Known limitation for a local single-user demo: every request comes from
127.0.0.1, so this is effectively one global bucket rather than a per-user
limit. A real deployment would key by authenticated user (tying into the
JWT/RBAC work that's deferred for this MVP — see docs/architecture.md)."""

import time
from collections import defaultdict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests: int | None = None, window_seconds: int | None = None):
        super().__init__(app)
        settings = get_settings()
        self.max_requests = max_requests if max_requests is not None else settings.rate_limit_requests
        self.window_seconds = window_seconds if window_seconds is not None else settings.rate_limit_window_seconds
        self._buckets: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next):
        client_key = request.client.host if request.client else "unknown"
        now = time.time()
        cutoff = now - self.window_seconds

        bucket = self._buckets[client_key]
        while bucket and bucket[0] < cutoff:
            bucket.pop(0)

        if len(bucket) >= self.max_requests:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please slow down and try again shortly."},
            )

        bucket.append(now)
        return await call_next(request)
