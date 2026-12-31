"""Dashboard KPIs, agent execution history, LLM provider settings, and audit logs."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, require_permissions
from shared.database.base import get_db
from shared.database.models import (
    AgentRun,
    AuditLog,
    Document,
    Incident,
    LlmUsage,
    ToolExecution,
)
from shared.schemas.agent import AgentRunOut
from shared.security.rbac import Permission
from shared.utilities.config import get_settings

router = APIRouter(prefix="/api/v1", tags=["Dashboard & Operations"])


@router.get("/dashboard/metrics")
def get_dashboard_metrics(
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    inc_q = db.query(Incident).filter(
        Incident.organization_id == org_id, Incident.is_deleted.is_(False)
    )
    total_incidents = inc_q.count()
    open_incidents = inc_q.filter(Incident.status.in_(["open", "investigating", "awaiting_approval"])).count()
    resolved_incidents = inc_q.filter(Incident.status.in_(["resolved", "closed"])).count()
    critical_incidents = inc_q.filter(Incident.severity == "critical").count()

    total_runs = db.query(AgentRun).filter(AgentRun.organization_id == org_id).count()
    completed_runs = (
        db.query(AgentRun)
        .filter(AgentRun.organization_id == org_id, AgentRun.status == "completed")
        .count()
    )
    agent_success_rate = round((completed_runs / total_runs) * 100, 1) if total_runs > 0 else 0.0

    doc_count = (
        db.query(Document)
        .filter(Document.organization_id == org_id, Document.is_deleted.is_(False))
        .count()
    )

    avg_resolution_hours = (
        db.query(
            func.avg(func.extract("epoch", Incident.resolved_at - Incident.created_at) / 3600.0)
        )
        .filter(Incident.organization_id == org_id, Incident.resolved_at.isnot(None))
        .scalar()
    )

    recent_events = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "total_incidents": total_incidents,
        "open_incidents": open_incidents,
        "resolved_incidents": resolved_incidents,
        "critical_incidents": critical_incidents,
        "average_resolution_hours": round(float(avg_resolution_hours or 0.0), 2),
        "agent_success_rate": agent_success_rate,
        "document_count": doc_count,
        "recent_activity": [
            {
                "id": str(e.id),
                "action": e.action,
                "resource_type": e.resource_type,
                "resource_id": e.resource_id,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_events
        ],
    }


@router.get("/agent-runs", response_model=list[AgentRunOut])
def list_agent_runs(
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> list[AgentRunOut]:
    runs = (
        db.query(AgentRun)
        .filter(AgentRun.organization_id == current_user.organization_id)
        .order_by(AgentRun.started_at.desc())
        .limit(50)
        .all()
    )
    return [
        AgentRunOut(
            id=r.id,
            incident_id=r.incident_id,
            status=r.status,
            current_node=r.current_node,
            iteration_count=r.iteration_count,
            error_message=r.error_message,
            started_at=r.started_at,
            completed_at=r.completed_at,
        )
        for r in runs
    ]


@router.get("/agent-runs/{run_id}")
def get_agent_run_details(
    run_id: UUID,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
):
    run = (
        db.query(AgentRun)
        .filter(AgentRun.id == run_id, AgentRun.organization_id == current_user.organization_id)
        .first()
    )
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent run not found")

    tools = (
        db.query(ToolExecution)
        .filter(ToolExecution.agent_run_id == run_id)
        .order_by(ToolExecution.created_at.asc())
        .all()
    )
    usage = db.query(LlmUsage).filter(LlmUsage.agent_run_id == run_id).all()

    return {
        "run": AgentRunOut(
            id=run.id,
            incident_id=run.incident_id,
            status=run.status,
            current_node=run.current_node,
            iteration_count=run.iteration_count,
            error_message=run.error_message,
            started_at=run.started_at,
            completed_at=run.completed_at,
        ),
        "tool_executions": [
            {
                "id": str(t.id),
                "mcp_server": t.mcp_server,
                "tool_name": t.tool_name,
                "status": t.status,
                "duration_ms": t.duration_ms,
                "created_at": t.created_at.isoformat(),
            }
            for t in tools
        ],
        "total_tokens": sum(u.total_tokens for u in usage),
        "estimated_cost_usd": float(sum(u.estimated_cost_usd for u in usage)),
    }


@router.get("/settings/llm-providers")
def get_llm_provider_settings(
    current_user: CurrentUser = Depends(require_permissions(Permission.SETTINGS_MANAGE)),
):
    """Return configured LLM provider status without exposing API keys."""
    settings = get_settings()
    return {
        "primary_provider": settings.primary_llm_provider,
        "mock_llm_mode": settings.mock_llm_mode,
        "providers": {
            "gemini": {
                "configured": bool(settings.gemini_api_key),
                "model": settings.gemini_model,
            },
            "openai": {
                "configured": bool(settings.openai_api_key),
                "model": settings.openai_model,
            },
            "anthropic": {
                "configured": bool(settings.anthropic_api_key),
                "model": settings.anthropic_model,
            },
        },
    }


@router.get("/audit-logs")
def list_audit_logs(
    current_user: CurrentUser = Depends(require_permissions(Permission.AUDIT_READ)),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == current_user.organization_id)
        .order_by(AuditLog.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": str(log_entry.id),
            "action": log_entry.action,
            "resource_type": log_entry.resource_type,
            "resource_id": log_entry.resource_id,
            "correlation_id": log_entry.correlation_id,
            "status": log_entry.status,
            "details": log_entry.details,
            "created_at": log_entry.created_at.isoformat(),
        }
        for log_entry in logs
    ]
