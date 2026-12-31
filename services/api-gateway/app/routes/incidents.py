"""Incident CRUD, autonomous investigation trigger, SSE streaming, and report retrieval."""

from datetime import datetime, timezone
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, get_correlation_id, require_permissions
from shared.database.base import get_db
from shared.database.models import AuditLog, Incident, IncidentEvent, IncidentReport
from shared.schemas.incident import (
    IncidentCreateRequest,
    IncidentOut,
    IncidentReportOut,
    IncidentUpdateRequest,
)
from shared.security.rbac import Permission
from shared.utilities.config import get_settings

router = APIRouter(prefix="/api/v1/incidents", tags=["Incidents"])


def _to_incident_out(inc: Incident) -> IncidentOut:
    return IncidentOut(
        id=inc.id,
        organization_id=inc.organization_id,
        title=inc.title,
        description=inc.description,
        severity=inc.severity,
        status=inc.status,
        category=inc.category,
        assigned_to=inc.assigned_to,
        external_ticket_id=inc.external_ticket_id,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
        resolved_at=inc.resolved_at,
    )


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreateRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_CREATE)),
    db: Session = Depends(get_db),
) -> IncidentOut:
    inc = Incident(
        organization_id=current_user.organization_id,
        created_by=current_user.id,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        category=payload.category,
        status="open",
    )
    db.add(inc)
    db.flush()
    db.add(
        IncidentEvent(
            incident_id=inc.id,
            organization_id=current_user.organization_id,
            event_type="incident.created",
            actor_type="user",
            actor_id=str(current_user.id),
            payload={"severity": payload.severity},
        )
    )
    db.add(
        AuditLog(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            correlation_id=get_correlation_id(request),
            action="incident.created",
            resource_type="incident",
            resource_id=str(inc.id),
        )
    )
    db.commit()
    db.refresh(inc)
    return _to_incident_out(inc)


@router.get("", response_model=list[IncidentOut])
def list_incidents(
    severity: str | None = None,
    status_filter: str | None = None,
    q: str | None = None,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> list[IncidentOut]:
    query = db.query(Incident).filter(
        Incident.organization_id == current_user.organization_id,
        Incident.is_deleted.is_(False),
    )
    if severity:
        query = query.filter(Incident.severity == severity)
    if status_filter:
        query = query.filter(Incident.status == status_filter)
    if q:
        pattern = f"%{q}%"
        query = query.filter(Incident.title.ilike(pattern) | Incident.description.ilike(pattern))
    items = query.order_by(Incident.created_at.desc()).all()
    return [_to_incident_out(i) for i in items]


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(
    incident_id: UUID,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> IncidentOut:
    inc = (
        db.query(Incident)
        .filter(
            Incident.id == incident_id,
            Incident.organization_id == current_user.organization_id,
            Incident.is_deleted.is_(False),
        )
        .first()
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    return _to_incident_out(inc)


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: UUID,
    payload: IncidentUpdateRequest,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_UPDATE)),
    db: Session = Depends(get_db),
) -> IncidentOut:
    inc = (
        db.query(Incident)
        .filter(
            Incident.id == incident_id,
            Incident.organization_id == current_user.organization_id,
            Incident.is_deleted.is_(False),
        )
        .first()
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    if payload.status is not None:
        inc.status = payload.status
        if payload.status in {"resolved", "closed"} and inc.resolved_at is None:
            inc.resolved_at = datetime.now(timezone.utc)
    if payload.severity is not None:
        inc.severity = payload.severity
    if payload.assigned_to is not None:
        inc.assigned_to = payload.assigned_to

    db.commit()
    db.refresh(inc)
    return _to_incident_out(inc)


@router.post("/{incident_id}/investigate")
async def start_investigation(
    incident_id: UUID,
    request: Request,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_INVESTIGATE)),
    db: Session = Depends(get_db),
):
    """Trigger autonomous LangGraph investigation for an incident."""
    inc = (
        db.query(Incident)
        .filter(
            Incident.id == incident_id,
            Incident.organization_id == current_user.organization_id,
            Incident.is_deleted.is_(False),
        )
        .first()
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    inc.status = "investigating"
    db.commit()

    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.agent_orchestrator_url}/internal/investigations/start",
                json={
                    "incident_id": str(inc.id),
                    "organization_id": str(inc.organization_id),
                    "title": inc.title,
                    "description": inc.description,
                    "severity": inc.severity,
                    "correlation_id": get_correlation_id(request),
                },
                headers={"X-Correlation-ID": get_correlation_id(request)},
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Agent orchestrator unavailable: {exc}",
        ) from exc


@router.get("/{incident_id}/stream")
async def stream_investigation(
    incident_id: UUID,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
):
    """Proxy SSE stream of live investigation events from Agent Orchestrator."""
    inc = (
        db.query(Incident)
        .filter(
            Incident.id == incident_id,
            Incident.organization_id == current_user.organization_id,
            Incident.is_deleted.is_(False),
        )
        .first()
    )
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")

    settings = get_settings()
    url = f"{settings.agent_orchestrator_url}/internal/investigations/{incident_id}/stream"

    async def event_generator():
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("GET", url) as resp:
                async for line in resp.aiter_lines():
                    if line:
                        yield f"{line}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/{incident_id}/report", response_model=IncidentReportOut)
def get_incident_report(
    incident_id: UUID,
    current_user: CurrentUser = Depends(require_permissions(Permission.INCIDENT_READ)),
    db: Session = Depends(get_db),
) -> IncidentReportOut:
    report = (
        db.query(IncidentReport)
        .filter(
            IncidentReport.incident_id == incident_id,
            IncidentReport.organization_id == current_user.organization_id,
        )
        .order_by(IncidentReport.created_at.desc())
        .first()
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Investigation report not found"
        )
    return IncidentReportOut(
        id=report.id,
        incident_id=report.incident_id,
        agent_run_id=report.agent_run_id,
        root_cause=report.root_cause,
        resolution_summary=report.resolution_summary,
        evidence_citations=report.evidence_citations,
        confidence_score=report.confidence_score,
        report_markdown=report.report_markdown,
        created_at=report.created_at,
    )
