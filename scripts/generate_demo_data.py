"""Generate realistic enterprise demonstration data (10 runbooks, 5 API docs, 100 logs, 10 historical incidents)."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

RUNBOOKS = [
    ("01_auth_api_http_500.md", "Authentication API HTTP 500 Runbook", "When `/api/v1/login` returns HTTP 500, check Redis session connectivity (`redis-cli ping`). Verify `JWT_SECRET_KEY` consistency across auth-api pods. Restart `auth-api` only after confirming Redis is healthy."),
    ("02_db_connection_pool_exhaustion.md", "Database Connection Pool Exhaustion", "Symptoms: `OperationalError: connection pool exhausted` and HTTP 503. Inspect `pg_stat_activity` for idle-in-transaction connections. Increase PgBouncer `max_client_conn` or terminate stale queries > 30s."),
    ("03_redis_cache_unavailable.md", "Redis Cache Unavailable", "Symptoms: `RedisConnectionError: Error 111`. Check Redis memory usage (`INFO memory`), eviction policy (`allkeys-lru`), and pod readiness. Failover to replica if primary is unresponsive."),
    ("04_payment_api_timeout.md", "Payment API Upstream Timeout", "Symptoms: HTTP 504 from `payment-api` calling external PSP. Verify circuit breaker state, increase upstream timeout to 15s temporarily, and inspect retry queue depth."),
    ("05_high_cpu_backend.md", "High CPU Usage in Backend Services", "Symptoms: CPU > 90% and elevated p99 latency. Capture `py-spy` flamegraph, check for regex backtracking or unindexed full-table scans, and scale HPA replicas."),
    ("06_rabbitmq_message_backlog.md", "RabbitMQ Message Backlog", "Symptoms: `document.ingestion` queue depth > 500. Check consumer prefetch count, inspect `document.dlq` for poison pills, and scale `ingestion-service` workers."),
    ("07_invalid_jwt_errors.md", "Invalid JWT Token Errors", "Symptoms: Spike in HTTP 401 `InvalidTokenError`. Verify NTP clock skew across nodes, check `JWT_SECRET_KEY` rotation window, and confirm token `type` claim."),
    ("08_database_query_latency.md", "Database Query Latency", "Symptoms: Slow API responses (> 2s) on `/incidents` or `/search`. Run `EXPLAIN ANALYZE` on `document_chunks` and `incidents`, verify HNSW vector index and GIN `tsv` index usage."),
    ("09_api_rate_limit_failures.md", "API Rate-Limit Failures (HTTP 429)", "Symptoms: Legitimate tenants receiving HTTP 429. Inspect Redis `ratelimit:*` keys, verify `X-Forwarded-For` header forwarding in Nginx, and adjust per-tier quota."),
    ("10_service_unavailable_post_deploy.md", "Service Unavailable After Deployment", "Symptoms: HTTP 502/503 immediately after ECS/Docker rollout. Check `/ready` endpoint failures, missing environment variables, or Alembic migration lock contention."),
]

API_DOCS = [
    ("01_auth_api_spec.md", "Auth API Specification", "Endpoints: `POST /api/v1/auth/login`, `POST /api/v1/auth/register`, `POST /api/v1/auth/refresh`. Returns `access_token` (30m) and `refresh_token` (7d). Requires Redis for rate limiting."),
    ("02_documents_api_spec.md", "Documents & RAG API", "Endpoints: `POST /api/v1/documents/upload` (25MB max, PDF/DOCX/TXT/MD/JSON/CSV), `POST /api/v1/documents/search` (Hybrid Dense + BM25 + RRF + CrossEncoder)."),
    ("03_incidents_api_spec.md", "Incidents & Investigation API", "Endpoints: `POST /api/v1/incidents`, `POST /api/v1/incidents/{id}/investigate`, `GET /api/v1/incidents/{id}/stream` (SSE)."),
    ("04_approvals_api_spec.md", "Human Approval API", "Endpoints: `GET /api/v1/approvals`, `POST /api/v1/approvals/{id}/decision`. Restricted to `Admin` and `Incident Manager` roles."),
    ("05_mcp_tool_gateway_spec.md", "MCP Tool Gateway API", "Internal endpoint `POST /internal/tools/invoke`. Enforces `approval_request_id` for all write tools and read-only SQL validation for `mcp-database-reader`."),
]

SCENARIOS = [
    ("auth-api", "ERROR", 500, "AUTH_REDIS_CONN_ERR", "RedisConnectionError: Error 111 connecting to redis:6379 during session lookup."),
    ("order-db-proxy", "CRITICAL", 503, "DB_POOL_EXHAUSTED", "psycopg.OperationalError: connection pool exhausted (active=50, max=50)."),
    ("redis-cache", "CRITICAL", 503, "REDIS_OOM", "OOM command not allowed when used memory > 'maxmemory'."),
    ("payment-api", "ERROR", 504, "PAY_GATEWAY_TIMEOUT", "Upstream PSP gateway timeout after 10000ms on /v1/charges."),
    ("api-gateway", "WARN", 200, "CPU_HIGH", "Worker CPU utilization at 94% for > 300s; p99 latency 1850ms."),
    ("ingestion-service", "ERROR", 500, "RMQ_BACKLOG", "RabbitMQ queue document.ingestion depth=742; consumer ack timeout."),
    ("auth-api", "WARN", 401, "JWT_SIGNATURE_ERR", "InvalidTokenError: Signature verification failed on /api/v1/auth/me."),
    ("agent-orchestrator", "WARN", 200, "DB_SLOW_QUERY", "Slow SQL query on document_chunks took 2450ms (seq scan detected)."),
    ("api-gateway", "WARN", 429, "GW_RATE_LIMIT", "Rate limit exceeded for IP 10.0.4.22 on /api/v1/documents/search."),
    ("ticket-service", "CRITICAL", 502, "POST_DEPLOY_502", "Readiness probe /ready failed after deployment v1.4.2: missing DB_URL."),
]


def main() -> None:
    base = Path("data")
    (base / "runbooks").mkdir(parents=True, exist_ok=True)
    (base / "api_docs").mkdir(parents=True, exist_ok=True)
    (base / "logs").mkdir(parents=True, exist_ok=True)
    (base / "incidents").mkdir(parents=True, exist_ok=True)

    for fname, title, body in RUNBOOKS:
        (base / "runbooks" / fname).write_text(f"# {title}\n\n{body}\n", encoding="utf-8")

    for fname, title, body in API_DOCS:
        (base / "api_docs" / fname).write_text(f"# {title}\n\n{body}\n", encoding="utf-8")

    now = datetime.now(timezone.utc)
    logs = []
    for i in range(100):
        svc, lvl, code, err_code, msg = SCENARIOS[i % len(SCENARIOS)]
        logs.append(
            {
                "id": f"log-{i + 1:03d}",
                "timestamp": (now - timedelta(minutes=100 - i)).isoformat(),
                "service": svc,
                "level": lvl,
                "status_code": code,
                "trace_id": f"tr-{svc[:4]}-{1000 + i}",
                "error_code": err_code,
                "message": msg,
            }
        )
    (base / "logs" / "structured_logs.json").write_text(json.dumps(logs, indent=2), encoding="utf-8")

    historical = []
    for idx, (fname, title, body) in enumerate(RUNBOOKS, start=1):
        historical.append(
            {
                "title": title.replace(" Runbook", ""),
                "symptoms": body.split(".")[0],
                "root_cause": f"Root cause documented in {fname}",
                "applied_resolution": body,
                "severity": "critical" if idx in {1, 2, 3, 10} else "high",
                "category": "authentication" if idx in {1, 7} else "database" if idx in {2, 8} else "backend_service",
            }
        )
    (base / "incidents" / "historical_incidents.json").write_text(
        json.dumps(historical, indent=2), encoding="utf-8"
    )
    print("Generated 10 runbooks, 5 API docs, 100 structured logs, and 10 historical incidents.")


if __name__ == "__main__":
    main()
