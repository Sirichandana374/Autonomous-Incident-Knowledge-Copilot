"""API Gateway middleware: Correlation ID, request logging, rate limiting, and error handling."""

import logging
import time
import uuid
from collections import defaultdict
from threading import Lock

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from shared.utilities.config import get_settings
from shared.utilities.logging import correlation_id_ctx

logger = logging.getLogger("api-gateway")

# In-memory fallback rate limiter store when Redis is unreachable in local/unit tests
_mem_rate_store: dict[str, list[float]] = defaultdict(list)
_mem_lock = Lock()


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Attach X-Correlation-ID to every request/response and log request latency."""

    async def dispatch(self, request: Request, call_next):
        corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.state.correlation_id = corr_id
        token = correlation_id_ctx.set(corr_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            response.headers["X-Correlation-ID"] = corr_id
            logger.info(
                "HTTP %s %s -> %s (%.2fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
            return response
        finally:
            correlation_id_ctx.reset(token)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Redis-backed sliding-window rate limiter with in-memory fallback."""

    def __init__(self, app, max_requests: int = 120, window_seconds: int = 60) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    async def dispatch(self, request: Request, call_next):
        if request.url.path in {"/health", "/ready", "/metrics", "/docs", "/openapi.json"}:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        limit = 30 if request.url.path.startswith("/api/v1/auth/") else self.max_requests
        key = f"ratelimit:{client_ip}:{request.url.path.split('/')[3] if len(request.url.path.split('/')) > 3 else 'root'}"

        allowed = self._check_rate_limit(key, limit)
        if not allowed:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "rate_limit_exceeded",
                    "detail": "Too many requests. Please retry later.",
                    "correlation_id": getattr(request.state, "correlation_id", "-"),
                },
            )
        return await call_next(request)

    def _check_rate_limit(self, key: str, limit: int) -> bool:
        settings = get_settings()
        try:
            import redis

            r = redis.Redis.from_url(settings.redis_url, socket_timeout=0.5)
            pipe = r.pipeline()
            pipe.incr(key)
            pipe.expire(key, self.window_seconds, nx=True)
            count, _ = pipe.execute()
            return int(count) <= limit
        except Exception:
            now = time.time()
            with _mem_lock:
                timestamps = [t for t in _mem_rate_store[key] if now - t < self.window_seconds]
                timestamps.append(now)
                _mem_rate_store[key] = timestamps
                return len(timestamps) <= limit


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized JSON exception handlers."""

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": "http_error",
                "detail": exc.detail,
                "correlation_id": getattr(request.state, "correlation_id", "-"),
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "internal_server_error",
                "detail": "An unexpected error occurred.",
                "correlation_id": getattr(request.state, "correlation_id", "-"),
            },
        )
