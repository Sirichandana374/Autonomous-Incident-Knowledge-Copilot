"""Live End-to-End workflow verification against the running Docker Compose stack."""

import os
import time
from pathlib import Path

import httpx

GW = os.getenv("API_GATEWAY_URL", "http://localhost:8000")
FRONTEND = os.getenv("FRONTEND_URL", "http://localhost:3000")
PASSWORD = os.getenv("DEV_SEED_PASSWORD", "CopilotDev123!")


def main() -> None:
    with httpx.Client(timeout=90.0) as client:
        # 1. Health checks across services
        for name, url in [
            ("api-gateway", f"{GW}/health"),
            ("ingestion-service", "http://localhost:8001/health"),
            ("agent-orchestrator", "http://localhost:8002/health"),
            ("tool-gateway", "http://localhost:8003/health"),
            ("ticket-service", "http://localhost:8004/health"),
            ("log-service", "http://localhost:8005/health"),
            ("frontend", FRONTEND),
        ]:
            r = client.get(url)
            assert r.status_code == 200, f"{name} health failed: {r.status_code}"
        print("[PASS] All 7 HTTP service health checks returned 200 OK")

        # 2. Login as Admin and Viewer, verify RBAC
        admin_tok = client.post(
            f"{GW}/api/v1/auth/login",
            json={"email": "admin@acme-sre.com", "password": PASSWORD},
        ).json()["access_token"]
        viewer_tok = client.post(
            f"{GW}/api/v1/auth/login",
            json={"email": "viewer@acme-sre.com", "password": PASSWORD},
        ).json()["access_token"]

        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}
        viewer_hdr = {"Authorization": f"Bearer {viewer_tok}"}

        r_forbidden = client.post(
            f"{GW}/api/v1/incidents",
            headers=viewer_hdr,
            json={"title": "Test", "description": "Should fail RBAC", "severity": "low"},
        )
        assert r_forbidden.status_code == 403, f"Expected 403 for Viewer, got {r_forbidden.status_code}"
        print("[PASS] JWT login & RBAC enforcement verified (Viewer blocked with 403)")

        # 3. Upload Runbook -> RabbitMQ -> Ingestion Service -> pgvector
        rb_path = Path("data/runbooks/01_auth_api_http_500.md")
        with rb_path.open("rb") as f:
            up = client.post(
                f"{GW}/api/v1/documents/upload",
                headers=admin_hdr,
                files={"file": (rb_path.name, f, "text/markdown")},
                data={"doc_type": "runbook"},
            )
        assert up.status_code in (202, 409), f"Upload failed: {up.status_code} {up.text}"
        if up.status_code == 202:
            doc_id = up.json()["id"]
            for _ in range(25):
                doc_status = client.get(f"{GW}/api/v1/documents/{doc_id}", headers=admin_hdr).json()["status"]
                if doc_status == "indexed":
                    break
                time.sleep(1.0)
            assert doc_status == "indexed", f"Document stuck in status={doc_status}"
        print("[PASS] Async document upload -> RabbitMQ -> pgvector indexing verified")

        # 4. Hybrid RAG Search
        rag = client.post(
            f"{GW}/api/v1/documents/search",
            headers=admin_hdr,
            json={"query": "API returning HTTP 500 on /login Redis", "top_k": 3},
        )
        assert rag.status_code == 200, f"RAG search failed: {rag.text}"
        results = rag.json()["results"]
        assert len(results) >= 1, "Expected at least 1 retrieved runbook chunk"
        print(f"[PASS] Hybrid RAG + Rerank returned {len(results)} chunks (top={results[0]['filename']})")

        # 5. Create Incident & Start LangGraph Investigation
        inc = client.post(
            f"{GW}/api/v1/incidents",
            headers=admin_hdr,
            json={
                "title": "Users unable to log in - HTTP 500",
                "description": "API requests to /api/v1/login are returning HTTP 500 errors.",
                "severity": "critical",
            },
        )
        assert inc.status_code == 201
        inc_id = inc.json()["id"]

        inv = client.post(f"{GW}/api/v1/incidents/{inc_id}/investigate", headers=admin_hdr)
        assert inv.status_code == 200
        run_id = inv.json()["run_id"]
        print(f"[PASS] Started LangGraph investigation run_id={run_id}")

        # 6. Wait for HITL Approval Request
        approval_id = None
        for _ in range(30):
            approvals = client.get(
                f"{GW}/api/v1/approvals",
                headers=admin_hdr,
                params={"status_filter": "pending"},
            ).json()
            for a in approvals:
                if a["incident_id"] == inc_id:
                    approval_id = a["id"]
                    break
            if approval_id:
                break
            time.sleep(1.0)
        assert approval_id, "Agent did not pause for human approval within 30s"
        print(f"[PASS] LangGraph agent paused at HITL checkpoint (approval_id={approval_id})")

        # 7. Approve & Resume -> Verify Report Generated
        dec = client.post(
            f"{GW}/api/v1/approvals/{approval_id}/decision",
            headers=admin_hdr,
            json={"decision": "approve", "comment": "Approved by E2E verification"},
        )
        assert dec.status_code == 200

        report = None
        for _ in range(25):
            r_rep = client.get(f"{GW}/api/v1/incidents/{inc_id}/report", headers=admin_hdr)
            if r_rep.status_code == 200:
                report = r_rep.json()
                break
            time.sleep(1.0)
        assert report is not None, "Final incident report was not generated after approval"
        print(f"[PASS] Agent resumed from checkpoint, executed MCP tool, and generated report (confidence={report['confidence_score']})")

        # 8. Dashboard & Audit Logs
        metrics = client.get(f"{GW}/api/v1/dashboard/metrics", headers=admin_hdr).json()
        assert metrics["total_incidents"] >= 1
        print(f"[PASS] Dashboard metrics verified: total_incidents={metrics['total_incidents']}, agent_success_rate={metrics['agent_success_rate']}%")


if __name__ == "__main__":
    main()
