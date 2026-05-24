"""
ShadowTrace — Simple in-memory rate limiter.
60 requests / minute per IP. Execution endpoints: 20 / minute.
"""

import time
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self._windows: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request, call_next):
        ip = request.client.host if request.client else "unknown"
        is_exec = "/api/executions/run" in request.url.path
        key = f"{ip}:exec" if is_exec else ip
        limit = 20 if is_exec else 60
        now = time.time()

        # Sliding window
        window = [t for t in self._windows[key] if now - t < 60]
        window.append(now)
        self._windows[key] = window

        if len(window) > limit:
            return JSONResponse(
                {"detail": f"Rate limit exceeded ({limit} req/min)"},
                status_code=429,
            )
        return await call_next(request)
