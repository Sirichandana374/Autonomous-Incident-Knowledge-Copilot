"""FastAPI application for Agent Orchestrator with LangGraph, RAG search, and SSE."""

import asyncio
import json
from collections import defaultdict
from datetime import datetime, timezone
from uuid import UUID

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Response
from fastapi.responses import StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.checkpointer import load_latest_checkpoint
from app.graph import build_investigation_graph
from app.nodes import action_execution, final_report_generation, verification
from app.state import IncidentAgentState
from shared.database.base import SessionLocal, get_db
from shared.database.models import AgentRun
from shared.rag.hybrid_retriever import HybridRetriever
from shared.rag.reranker import get_reranker
from shared.schemas.agent import InvestigationResumeRequest, InvestigationStartRequest
from shared.schemas.common import HealthResponse, ReadyResponse
from shared.utilities.config import get_settings
from shared.utilities.logging import configure_logging
from shared.utilities.telemetry import init_telemetry

settings = get_settings()
configure_logging("agent-orchestrator", settings.log_level)
init_telemetry("agent-orchestrator", settings.otel_enabled)

app = FastAPI(title="Agent Orchestrator", version="1.0.0")
_compiled_graph = build_investigation_graph()
_sse_queues: dict[str, list[asyncio.Queue]] = defaultdict(list)


class RagSearchPayload(BaseModel):
    query: str
    top_k: int = 5
    doc_type: str | None = None
    organization_id: UUID


def _publish_sse(incident_id: str, event: str, data: dict) -> None:
    payload = f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"
    for q in _sse_queues.get(incident_id, []):
        q.put_nowait(payload)


def _run_investigation_bg(initial_state: IncidentAgentState) -> None:
    inc_id = initial_state["incident_id"]
    _publish_sse(inc_id, "investigation_started", {"run_id": initial_state["run_id"]})
    try:
        final_state = _compiled_graph.invoke(initial_state)
        if final_state.get("paused_for_approval"):
            _publish_sse(
                inc_id,
                "approval_required",
                {
                    "run_id": initial_state["run_id"],
                    "approval_request_id": final_state.get("approval_request_id"),
                    "selected_tool": final_state.get("selected_tool"),
                },
            )
        else:
            _publish_sse(
                inc_id,
                "investigation_completed",
                {
                    "run_id": initial_state["run_id"],
                    "root_cause": final_state.get("root_cause"),
                    "confidence_score": final_state.get("confidence_score"),
                },
            )
    except Exception as exc:
        with SessionLocal() as db:
            run = db.query(AgentRun).filter(AgentRun.id == UUID(initial_state["run_id"])).first()
            if run:
                run.status = "failed"
                run.error_message = str(exc)
                db.commit()
        _publish_sse(inc_id, "investigation_failed", {"error": str(exc)})


def _resume_investigation_bg(run_id: UUID, req: InvestigationResumeRequest) -> None:
    with SessionLocal() as db:
        state_dict = load_latest_checkpoint(db, run_id)
        if not state_dict:
            return
        run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
        if run:
            run.status = "running"
            db.commit()

    state: IncidentAgentState = dict(state_dict)  # type: ignore[assignment]
    state["paused_for_approval"] = False
    state["approval_comment"] = req.comment

    if req.decision == "approve":
        state["approval_status"] = "approved"
        if req.modified_args and state.get("selected_tool"):
            state["selected_tool"]["args"] = req.modified_args
        state = action_execution(state)
        state = verification(state)
        state = final_report_generation(state)
    elif req.decision == "reject":
        state["approval_status"] = "rejected"
        state["verification_passed"] = False
        state = final_report_generation(state)
    else:
        state["approval_status"] = "modification_requested"
        if req.modified_args and state.get("selected_tool"):
            state["selected_tool"]["args"] = req.modified_args
        state = final_report_generation(state)

    _publish_sse(
        state["incident_id"],
        "investigation_completed",
        {"run_id": str(run_id), "approval_decision": req.decision},
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="agent-orchestrator", timestamp=datetime.now(timezone.utc))


@app.get("/ready", response_model=ReadyResponse)
def ready() -> ReadyResponse:
    db_ok = False
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False
    return ReadyResponse(
        status="ready" if db_ok else "degraded",
        service="agent-orchestrator",
        checks={"database": db_ok},
    )


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/internal/investigations/start")
def start_investigation(
    payload: InvestigationStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    run = AgentRun(
        incident_id=payload.incident_id,
        organization_id=payload.organization_id,
        status="running",
        current_node="incident_intake",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    initial_state: IncidentAgentState = {
        "run_id": str(run.id),
        "incident_id": str(payload.incident_id),
        "organization_id": str(payload.organization_id),
        "correlation_id": payload.correlation_id,
        "incident_title": payload.title,
        "incident_description": payload.description,
        "severity": payload.severity,
        "iteration_count": 0,
        "max_iterations": 10,
        "errors": [],
    }
    background_tasks.add_task(_run_investigation_bg, initial_state)
    return {"run_id": str(run.id), "status": "running"}


@app.post("/internal/investigations/{run_id}/resume")
def resume_investigation(
    run_id: UUID,
    payload: InvestigationResumeRequest,
    background_tasks: BackgroundTasks,
):
    background_tasks.add_task(_resume_investigation_bg, run_id, payload)
    return {"run_id": str(run_id), "status": "resuming", "decision": payload.decision}


@app.get("/internal/investigations/{incident_id}/stream")
async def stream_events(incident_id: UUID):
    queue: asyncio.Queue = asyncio.Queue()
    key = str(incident_id)
    _sse_queues[key].append(queue)

    async def generator():
        try:
            yield f"event: connected\ndata: {json.dumps({'incident_id': key})}\n\n"
            while True:
                msg = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield msg
        except asyncio.TimeoutError:
            yield "event: keepalive\ndata: {}\n\n"
        finally:
            if queue in _sse_queues.get(key, []):
                _sse_queues[key].remove(queue)

    return StreamingResponse(generator(), media_type="text/event-stream")


@app.post("/internal/rag/search")
def rag_search(payload: RagSearchPayload, db: Session = Depends(get_db)):
    retriever = HybridRetriever()
    candidates = retriever.retrieve_candidates(
        db=db,
        organization_id=payload.organization_id,
        query=payload.query,
        doc_type=payload.doc_type,
        candidate_limit=20,
    )
    reranked = get_reranker().rerank(payload.query, candidates, top_k=payload.top_k)
    return {
        "query": payload.query,
        "results": [
            {
                "chunk_id": c.chunk_id,
                "document_id": c.document_id,
                "filename": c.filename,
                "page_number": c.page_number,
                "content": c.content,
                "score": round(c.rerank_score, 4),
                "metadata": c.metadata,
            }
            for c in reranked
        ],
    }
