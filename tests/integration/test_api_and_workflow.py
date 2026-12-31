"""Integration tests for API Gateway health, OpenAPI, and Ticket/Log services."""

import sys
from pathlib import Path

from fastapi.testclient import TestClient


def _import_service_app(rel_dir: str):
    import importlib.util

    svc_dir = Path(__file__).resolve().parents[2] / rel_dir
    svc_str = str(svc_dir)
    if svc_str in sys.path:
        sys.path.remove(svc_str)
    sys.path.insert(0, svc_str)
    for key in list(sys.modules.keys()):
        if key == "app" or key.startswith("app."):
            del sys.modules[key]
    spec = importlib.util.spec_from_file_location("app.main", svc_dir / "app" / "main.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.app  # type: ignore


def test_ticket_service_crud_lifecycle():
    app = _import_service_app("services/ticket-service")
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    created = client.post(
        "/tickets",
        json={
            "title": "Auth API 500",
            "description": "Redis session store down",
            "severity": "critical",
            "organization_id": "org-1",
        },
    )
    assert created.status_code == 201
    ticket_id = created.json()["ticket_id"]

    fetched = client.get(f"/tickets/{ticket_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "open"

    assigned = client.post(f"/tickets/{ticket_id}/assign", json={"assignee": "sre-oncall"})
    assert assigned.status_code == 200
    assert assigned.json()["assignee"] == "sre-oncall"


def test_log_service_search_and_health():
    app = _import_service_app("services/log-service")
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    res = client.get("/logs/search", params={"q": "RedisConnectionError"})
    assert res.status_code == 200
    assert res.json()["count"] >= 1

    health = client.get("/logs/services/auth-api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "degraded"
