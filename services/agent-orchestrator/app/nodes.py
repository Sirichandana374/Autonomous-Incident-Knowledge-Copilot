"""All 14 LangGraph nodes for the Autonomous Incident Investigation Agent."""

import logging
from datetime import UTC, datetime
from uuid import UUID

import httpx

from app.checkpointer import save_checkpoint
from app.state import IncidentAgentState
from shared.database.base import SessionLocal
from shared.database.models import (
    AgentRun,
    ApprovalRequest,
    Incident,
    IncidentEvent,
    IncidentReport,
)
from shared.llm.router import MultiLlmRouter
from shared.memory.episodic_memory import EpisodicMemory
from shared.memory.working_memory import WorkingMemory
from shared.rag.context_builder import build_rag_context
from shared.rag.hybrid_retriever import HybridRetriever
from shared.rag.reranker import get_reranker
from shared.utilities.config import get_settings

logger = logging.getLogger("agent-nodes")

_llm_router = MultiLlmRouter()
_working_memory = WorkingMemory()
_episodic_memory = EpisodicMemory()
_retriever = HybridRetriever()


def _emit_and_checkpoint(node_name: str, state: IncidentAgentState) -> None:
    run_id = UUID(state["run_id"])
    org_id = state["organization_id"]
    _working_memory.save_context(org_id, state["run_id"], dict(state))
    try:
        with SessionLocal() as db:
            save_checkpoint(db, run_id, node_name, dict(state))
    except Exception as exc:
        logger.warning("Checkpoint save skipped for %s: %s", node_name, exc)


def incident_intake(state: IncidentAgentState) -> IncidentAgentState:
    state["iteration_count"] = int(state.get("iteration_count", 0)) + 1
    state.setdefault("errors", [])
    state.setdefault("max_iterations", 10)
    state["paused_for_approval"] = False
    _emit_and_checkpoint("incident_intake", state)
    return state


def intent_classification(state: IncidentAgentState) -> IncidentAgentState:
    text = f"{state.get('incident_title', '')} {state.get('incident_description', '')}".lower()
    if any(k in text for k in ["login", "jwt", "auth", "token", "401", "500"]):
        category = "authentication"
    elif any(k in text for k in ["database", "postgres", "pool", "sql", "deadlock"]):
        category = "database"
    elif any(k in text for k in ["redis", "cache"]):
        category = "cache"
    elif any(k in text for k in ["rate limit", "429", "throttle"]):
        category = "rate_limit"
    elif any(k in text for k in ["timeout", "504", "gateway", "payment"]):
        category = "network_timeout"
    else:
        category = "backend_service"
    state["intent_category"] = category
    _emit_and_checkpoint("intent_classification", state)
    return state


def severity_assessment(state: IncidentAgentState) -> IncidentAgentState:
    text = f"{state.get('incident_title', '')} {state.get('incident_description', '')}".lower()
    if any(k in text for k in ["500", "unable to log in", "outage", "down", "critical", "exhausted"]):
        state["severity"] = "critical"
    elif any(k in text for k in ["timeout", "503", "504", "high"]):
        state["severity"] = "high"
    else:
        state["severity"] = state.get("severity", "medium")
    _emit_and_checkpoint("severity_assessment", state)
    return state


def query_understanding(state: IncidentAgentState) -> IncidentAgentState:
    title = state.get("incident_title", "")
    desc = state.get("incident_description", "")
    category = state.get("intent_category", "backend")
    state["search_queries"] = [
        f"{title} {desc}".strip(),
        f"{category} troubleshooting runbook",
    ]
    _emit_and_checkpoint("query_understanding", state)
    return state


def knowledge_retrieval(state: IncidentAgentState) -> dict:
    query = (state.get("search_queries") or [state.get("incident_title", "")])[0]
    org_id = UUID(state["organization_id"])
    docs_out: list[dict] = []
    citations: list[dict] = []
    errors: list[str] = []
    try:
        with SessionLocal() as db:
            candidates = _retriever.retrieve_candidates(db, org_id, query, candidate_limit=20)
            reranked = get_reranker().rerank(query, candidates, top_k=5)
            _, citations = build_rag_context(reranked)
            docs_out = [
                {
                    "chunk_id": c.chunk_id,
                    "filename": c.filename,
                    "page_number": c.page_number,
                    "content": c.content,
                    "score": round(c.rerank_score, 4),
                }
                for c in reranked
            ]
    except Exception as exc:
        errors.append(f"RAG retrieval error: {exc}")
    _emit_and_checkpoint("knowledge_retrieval", state)
    return {"retrieved_docs": docs_out, "citations": citations, "errors": errors}


def log_investigation(state: IncidentAgentState) -> dict:
    settings = get_settings()
    findings: list[dict] = []
    errors: list[str] = []
    query = state.get("incident_title", "error")
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(
                f"{settings.tool_gateway_url}/internal/tools/invoke",
                json={
                    "agent_run_id": state["run_id"],
                    "organization_id": state["organization_id"],
                    "mcp_server": "mcp-log-lookup",
                    "tool_name": "search_logs",
                    "args": {"query": query, "limit": 5},
                    "is_write_operation": False,
                    "correlation_id": state.get("correlation_id", "-"),
                },
            )
            if resp.status_code == 200:
                findings = resp.json().get("result", {}).get("logs", [])
    except Exception as exc:
        errors.append(f"Log investigation fallback: {exc}")
    _emit_and_checkpoint("log_investigation", state)
    return {"log_findings": findings, "errors": errors}


def historical_incident_search(state: IncidentAgentState) -> dict:
    matches: list[dict] = []
    errors: list[str] = []
    try:
        with SessionLocal() as db:
            matches = _episodic_memory.search_similar(
                db,
                UUID(state["organization_id"]),
                f"{state.get('incident_title', '')} {state.get('incident_description', '')}",
                limit=3,
            )
    except Exception as exc:
        errors.append(f"Episodic search error: {exc}")
    _emit_and_checkpoint("historical_incident_search", state)
    return {"historical_matches": matches, "errors": errors}


def root_cause_analysis(state: IncidentAgentState) -> IncidentAgentState:
    docs = state.get("retrieved_docs", [])
    logs = state.get("log_findings", [])
    hist = state.get("historical_matches", [])

    evidence_summary = (
        f"Incident: {state.get('incident_title')} — {state.get('incident_description')}\n"
        f"Retrieved Docs ({len(docs)}): {[d.get('filename') for d in docs]}\n"
        f"Log Findings ({len(logs)}): {[log_item.get('message') for log_item in logs[:3]]}\n"
        f"Historical Matches ({len(hist)}): {[h.get('title') for h in hist]}\n"
    )
    with SessionLocal() as db:
        llm_resp = _llm_router.generate(
            prompt=f"Analyze root cause strictly from this evidence:\n{evidence_summary}",
            organization_id=UUID(state["organization_id"]),
            agent_run_id=UUID(state["run_id"]),
            db=db,
        )

    if logs:
        top_msg = logs[0].get("message", "Service error detected in logs")
        state["root_cause"] = f"{top_msg}. {llm_resp.content}"
        state["confidence_score"] = 0.85
    elif docs:
        state["root_cause"] = f"Matched runbook {docs[0].get('filename')}. {llm_resp.content}"
        state["confidence_score"] = 0.75
    else:
        state["root_cause"] = (
            "Insufficient internal logs or runbook evidence to confirm root cause; "
            "additional manual investigation recommended."
        )
        state["confidence_score"] = 0.35

    _emit_and_checkpoint("root_cause_analysis", state)
    return state


def resolution_recommendation(state: IncidentAgentState) -> IncidentAgentState:
    category = state.get("intent_category", "backend_service")
    state["recommended_resolution"] = (
        f"1. Inspect {category} dependencies and recent configuration changes.\n"
        f"2. Create/update an incident ticket with gathered evidence and assign on-call owner.\n"
        f"3. Apply runbook remediation after human approval."
    )
    _emit_and_checkpoint("resolution_recommendation", state)
    return state


def tool_selection(state: IncidentAgentState) -> IncidentAgentState:
    # If already approved or rejected, skip re-selecting the write tool
    if state.get("approval_status") in {"approved", "rejected"}:
        _emit_and_checkpoint("tool_selection", state)
        return state

    state["selected_tool"] = {
        "mcp_server": "mcp-ticketing",
        "tool_name": "create_ticket",
        "args": {
            "title": f"[{state.get('severity', 'medium').upper()}] {state.get('incident_title', 'Incident')}",
            "description": state.get("root_cause", state.get("incident_description", "")),
            "severity": state.get("severity", "medium"),
            "organization_id": state["organization_id"],
            "incident_id": state["incident_id"],
        },
        "is_write_operation": True,
        "risk_level": "medium",
    }
    _emit_and_checkpoint("tool_selection", state)
    return state


def human_approval(state: IncidentAgentState) -> IncidentAgentState:
    """Create ApprovalRequest and pause execution at durable checkpoint."""
    selected = state.get("selected_tool") or {}
    if state.get("approval_status") == "approved":
        state["paused_for_approval"] = False
        return state

    with SessionLocal() as db:
        req = ApprovalRequest(
            agent_run_id=UUID(state["run_id"]),
            incident_id=UUID(state["incident_id"]),
            organization_id=UUID(state["organization_id"]),
            tool_name=selected.get("tool_name", "create_ticket"),
            mcp_server=selected.get("mcp_server", "mcp-ticketing"),
            proposed_action=f"Execute {selected.get('tool_name', 'create_ticket')} on {selected.get('mcp_server', 'mcp-ticketing')}",
            tool_args=selected.get("args", {}),
            reason=state.get("root_cause", "Remediation tracking required"),
            evidence=state.get("citations", []),
            expected_impact="Creates an external incident tracking ticket and notifies on-call.",
            risk_level=selected.get("risk_level", "medium"),
            status="pending",
        )
        db.add(req)
        run = db.query(AgentRun).filter(AgentRun.id == UUID(state["run_id"])).first()
        if run:
            run.status = "paused_approval"
            run.current_node = "human_approval"
        inc = db.query(Incident).filter(Incident.id == UUID(state["incident_id"])).first()
        if inc:
            inc.status = "awaiting_approval"
        db.commit()
        db.refresh(req)

        state["approval_request_id"] = str(req.id)
        state["approval_status"] = "pending"
        state["paused_for_approval"] = True

    _emit_and_checkpoint("human_approval", state)
    return state


def action_execution(state: IncidentAgentState) -> IncidentAgentState:
    """Invoke Tool Gateway with server-verified approval_request_id."""
    selected = state.get("selected_tool") or {}
    settings = get_settings()
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                f"{settings.tool_gateway_url}/internal/tools/invoke",
                json={
                    "agent_run_id": state["run_id"],
                    "organization_id": state["organization_id"],
                    "mcp_server": selected.get("mcp_server", "mcp-ticketing"),
                    "tool_name": selected.get("tool_name", "create_ticket"),
                    "args": selected.get("args", {}),
                    "is_write_operation": True,
                    "approval_request_id": state.get("approval_request_id"),
                    "correlation_id": state.get("correlation_id", "-"),
                },
            )
            state["execution_result"] = resp.json() if resp.status_code == 200 else {"error": resp.text}
    except Exception as exc:
        state["execution_result"] = {"status": "error", "error": str(exc)}
    _emit_and_checkpoint("action_execution", state)
    return state


def verification(state: IncidentAgentState) -> IncidentAgentState:
    res = state.get("execution_result") or {}
    state["verification_passed"] = res.get("status") == "success"
    _emit_and_checkpoint("verification", state)
    return state


def final_report_generation(state: IncidentAgentState) -> IncidentAgentState:
    report_md = (
        f"# Incident Investigation Report\n\n"
        f"**Incident:** {state.get('incident_title')}\n"
        f"**Category:** {state.get('intent_category')} | **Severity:** {state.get('severity')}\n\n"
        f"## Root Cause Analysis\n{state.get('root_cause')}\n\n"
        f"## Recommended Resolution\n{state.get('recommended_resolution')}\n\n"
        f"## Action & Verification\n"
        f"- Approval Status: `{state.get('approval_status', 'none')}`\n"
        f"- Verification Passed: `{state.get('verification_passed', False)}`\n"
    )
    state["final_report"] = report_md

    with SessionLocal() as db:
        db.add(
            IncidentReport(
                incident_id=UUID(state["incident_id"]),
                organization_id=UUID(state["organization_id"]),
                agent_run_id=UUID(state["run_id"]),
                root_cause=state.get("root_cause", ""),
                resolution_summary=state.get("recommended_resolution", ""),
                evidence_citations=state.get("citations", []),
                confidence_score=float(state.get("confidence_score", 0.5)),
                report_markdown=report_md,
            )
        )
        run = db.query(AgentRun).filter(AgentRun.id == UUID(state["run_id"])).first()
        if run:
            run.status = "completed"
            run.current_node = "final_report_generation"
            run.completed_at = datetime.now(UTC)
        inc = db.query(Incident).filter(Incident.id == UUID(state["incident_id"])).first()
        if inc:
            inc.status = "resolved" if state.get("verification_passed") else "open"
            inc.category = state.get("intent_category")
            if state.get("verification_passed"):
                inc.resolved_at = datetime.now(UTC)
        db.add(
            IncidentEvent(
                incident_id=UUID(state["incident_id"]),
                organization_id=UUID(state["organization_id"]),
                event_type="investigation.completed",
                actor_type="agent",
                actor_id=state["run_id"],
                payload={"confidence": state.get("confidence_score", 0.5)},
            )
        )
        db.commit()

    _emit_and_checkpoint("final_report_generation", state)
    return state
