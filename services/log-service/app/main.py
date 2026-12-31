"""Structured Log & Distributed Trace Service (Mocked ELK/Datadog interface)."""

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from shared.schemas.common import HealthResponse, ReadyResponse
from shared.utilities.config import get_settings
from shared.utilities.logging import configure_logging

settings = get_settings()
configure_logging("log-service", settings.log_level)

app = FastAPI(title="Log Service", version="1.0.0")

# Built-in realistic baseline logs + optional data/logs/structured_logs.json
_DEFAULT_LOGS: list[dict] = [
    {
        "id": "log-001",
        "timestamp": "2026-12-31T09:58:12Z",
        "service": "auth-api",
        "level": "ERROR",
        "status_code": 500,
        "trace_id": "tr-auth-9910",
        "message": "RedisConnectionError: Error 111 connecting to redis:6379. Connection refused during session lookup.",
        "error_code": "AUTH_REDIS_CONN_ERR",
    },
    {
        "id": "log-002",
        "timestamp": "2026-12-31T09:58:15Z",
        "service": "auth-api",
        "level": "ERROR",
        "status_code": 500,
        "trace_id": "tr-auth-9911",
        "message": "Unhandled exception in POST /api/v1/login: session store unavailable",
        "error_code": "AUTH_500_SESSION",
    },
    {
        "id": "log-003",
        "timestamp": "2026-12-31T09:59:02Z",
        "service": "payment-api",
        "level": "ERROR",
        "status_code": 504,
        "trace_id": "tr-pay-4402",
        "message": "Upstream gateway timeout after 10000ms calling stripe-proxy",
        "error_code": "PAY_GATEWAY_TIMEOUT",
    },
    {
        "id": "log-004",
        "timestamp": "2026-12-31T09:59:45Z",
        "service": "order-db-proxy",
        "level": "CRITICAL",
        "status_code": 503,
        "trace_id": "tr-db-7712",
        "message": "psycopg.OperationalError: connection pool exhausted (active=50, max=50, waiting=118)",
        "error_code": "DB_POOL_EXHAUSTED",
    },
    {
        "id": "log-005",
        "timestamp": "2026-12-31T10:00:10Z",
        "service": "api-gateway",
        "level": "WARN",
        "status_code": 429,
        "trace_id": "tr-gw-1120",
        "message": "Rate limit threshold exceeded for tenant_id=org-default on /api/v1/search",
        "error_code": "GW_RATE_LIMIT",
    },
]


def _load_logs() -> list[dict]:
    seed_file = Path("data/logs/structured_logs.json")
    if seed_file.exists():
        try:
            loaded = json.loads(seed_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list) and loaded:
                return loaded
        except Exception:
            pass
    return _DEFAULT_LOGS


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="log-service", timestamp=datetime.now(timezone.utc))


@app.get("/ready", response_model=ReadyResponse)
def ready() -> ReadyResponse:
    return ReadyResponse(status="ready", service="log-service", checks={"log_store": True})


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/logs/search")
def search_logs(q: str = "", service: str | None = None, level: str | None = None, limit: int = 20):
    logs = _load_logs()
    q_lower = q.lower().strip()
    results = []
    for entry in logs:
        if service and entry.get("service") != service:
            continue
        if level and entry.get("level", "").upper() != level.upper():
            continue
        if q_lower:
            haystack = f"{entry.get('service', '')} {entry.get('message', '')} {entry.get('error_code', '')}".lower()
            if not any(tok in haystack for tok in q_lower.split()):
                continue
        results.append(entry)
    return {"count": len(results[:limit]), "logs": results[:limit]}


@app.get("/logs/errors/recent")
def recent_errors(limit: int = 10):
    logs = [e for e in _load_logs() if e.get("level") in {"ERROR", "CRITICAL"}]
    return {"count": len(logs[:limit]), "errors": logs[:limit]}


@app.get("/logs/errors/{error_id}")
def get_error_details(error_id: str):
    for entry in _load_logs():
        if entry.get("id") == error_id or entry.get("error_code") == error_id:
            return entry
    raise HTTPException(status_code=404, detail="Error log not found")


@app.get("/logs/traces/{trace_id}")
def get_trace_details(trace_id: str):
    spans = [e for e in _load_logs() if e.get("trace_id") == trace_id]
    if not spans:
        raise HTTPException(status_code=404, detail="Trace not found")
    return {"trace_id": trace_id, "spans": spans}


@app.get("/logs/services/{service_name}/health")
def get_service_health(service_name: str):
    svc_logs = [e for e in _load_logs() if e.get("service") == service_name]
    err_count = sum(1 for e in svc_logs if e.get("level") in {"ERROR", "CRITICAL"})
    status_str = "degraded" if err_count > 0 else "healthy"
    return {
        "service": service_name,
        "status": status_str,
        "recent_errors": err_count,
        "total_events": len(svc_logs),
    }
