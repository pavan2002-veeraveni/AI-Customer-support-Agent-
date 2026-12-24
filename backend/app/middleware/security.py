"""Security headers, sliding-window rate limiter, and PII-safe error handlers."""
from __future__ import annotations

import collections
import logging
import time
from typing import Deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.utils.pii_redaction import redact

logger = logging.getLogger("support_agent.security")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/auth") else response.headers.get("Cache-Control", "no-cache")
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight in-memory sliding-window rate limiter (use Redis in multi-replica prod)."""

    def __init__(self, app, max_requests: int | None = None, window_seconds: int | None = None):
        super().__init__(app)
        settings = get_settings()
        self.max_requests = max_requests or settings.RATE_LIMIT_REQUESTS
        self.window_seconds = window_seconds or settings.RATE_LIMIT_WINDOW_SECONDS
        self._hits: dict[str, Deque[float]] = collections.defaultdict(collections.deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/api/health", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._hits[client_ip]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
            )
        bucket.append(now)
        return await call_next(request)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(Exception)
    async def _unhandled_exception(_request: Request, exc: Exception):
        safe_msg = redact(str(exc))
        logger.exception("Unhandled error: %s", safe_msg)
        return JSONResponse(
            status_code=500,
            content={"detail": "An internal server error occurred."},
        )
