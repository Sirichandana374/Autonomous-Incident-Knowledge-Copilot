"""Health, readiness, and Prometheus metrics endpoints."""

from datetime import datetime, timezone

import redis
from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import text

from shared.database.base import SessionLocal
from shared.schemas.common import HealthResponse, ReadyResponse
from shared.utilities.config import get_settings

router = APIRouter(tags=["Operational"])

REQUEST_COUNTER = Counter("api_gateway_health_checks_total", "Total health check calls")


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    REQUEST_COUNTER.inc()
    return HealthResponse(
        status="ok",
        service="api-gateway",
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/ready", response_model=ReadyResponse)
def readiness_check() -> ReadyResponse:
    settings = get_settings()
    checks = {"database": False, "redis": False}

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            checks["database"] = True
    except Exception:
        checks["database"] = False

    try:
        r = redis.Redis.from_url(settings.redis_url, socket_timeout=1.0)
        checks["redis"] = bool(r.ping())
    except Exception:
        checks["redis"] = False

    overall = "ready" if all(checks.values()) else "degraded"
    return ReadyResponse(status=overall, service="api-gateway", checks=checks)


@router.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
