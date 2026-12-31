"""Human-in-the-Loop (HITL) approval queue and decision endpoints."""

from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, get_correlation_id, require_permissions
from shared.database.base import get_db
from shared.database.models import ApprovalDecision, ApprovalRequest, AuditLog
from shared.schemas.approval import ApprovalDecisionRequest, ApprovalRequestOut
from shared.security.rbac import Permission
from shared.utilities.config import get_settings

router = APIRouter(prefix="/api/v1/approvals", tags=["Human Approvals"])


def _to_approval_out(req: ApprovalRequest) -> ApprovalRequestOut:
    return ApprovalRequestOut(
        id=req.id,
        agent_run_id=req.agent_run_id,
        incident_id=req.incident_id,
        tool_name=req.tool_name,
        mcp_server=req.mcp_server,
        proposed_action=req.proposed_action,
        tool_args=req.tool_args,
        reason=req.reason,
        evidence=req.evidence,
        expected_impact=req.expected_impact,
        risk_level=req.risk_level,
        status=req.status,
        created_at=req.created_at,
    )


@router.get("", response_model=list[ApprovalRequestOut])
def list_approvals(
    status_filter: str | None = None,
    current_user: CurrentUser = Depends(require_permissions(Permission.APPROVAL_READ)),
    db: Session = Depends(get_db),
) -> list[ApprovalRequestOut]:
    query = db.query(ApprovalRequest).filter(
        ApprovalRequest.organization_id == current_user.organization_id
    )
    if status_filter:
        query = query.filter(ApprovalRequest.status == status_filter)
    rows = query.order_by(ApprovalRequest.created_at.desc()).all()
    return [_to_approval_out(r) for r in rows]


@router.get("/{approval_id}", response_model=ApprovalRequestOut)
def get_approval(
    approval_id: UUID,
    current_user: CurrentUser = Depends(require_permissions(Permission.APPROVAL_READ)),
    db: Session = Depends(get_db),
) -> ApprovalRequestOut:
    req = (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
    return _to_approval_out(req)


@router.post("/{approval_id}/decision")
async def decide_approval(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permissions(Permission.APPROVAL_DECIDE)),
    db: Session = Depends(get_db),
):
    """Record human decision (approve/reject/request_modification) and resume agent checkpoint."""
    req = (
        db.query(ApprovalRequest)
        .filter(
            ApprovalRequest.id == approval_id,
            ApprovalRequest.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found")
    if req.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request already decided with status '{req.status}'",
        )

    status_map = {
        "approve": "approved",
        "reject": "rejected",
        "request_modification": "modification_requested",
    }
    req.status = status_map[payload.decision]
    if payload.modified_args:
        req.tool_args = payload.modified_args

    db.add(
        ApprovalDecision(
            approval_request_id=req.id,
            decided_by=current_user.id,
            decision=payload.decision,
            comment=payload.comment,
            modified_args=payload.modified_args,
        )
    )
    db.add(
        AuditLog(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            correlation_id=get_correlation_id(request),
            action=f"approval.{payload.decision}",
            resource_type="approval_request",
            resource_id=str(req.id),
            details={"tool_name": req.tool_name, "comment": payload.comment},
        )
    )
    db.commit()

    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{settings.agent_orchestrator_url}/internal/investigations/{req.agent_run_id}/resume",
                json={
                    "approval_request_id": str(req.id),
                    "decision": payload.decision,
                    "comment": payload.comment,
                    "modified_args": payload.modified_args,
                },
                headers={"X-Correlation-ID": get_correlation_id(request)},
            )
            resp.raise_for_status()
            return {"status": req.status, "agent_resume": resp.json()}
    except httpx.HTTPError:
        return {"status": req.status, "agent_resume": "queued"}
