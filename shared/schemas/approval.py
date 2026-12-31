"""Human-in-the-loop (HITL) approval Pydantic schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ApprovalRequestOut(BaseModel):
    id: UUID
    agent_run_id: UUID
    incident_id: UUID
    tool_name: str
    mcp_server: str
    proposed_action: str
    tool_args: dict[str, Any]
    reason: str
    evidence: list[dict[str, Any]]
    expected_impact: str
    risk_level: str
    status: str
    created_at: datetime


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject|request_modification)$")
    comment: str = Field(default="", max_length=1000)
    modified_args: dict[str, Any] | None = None
