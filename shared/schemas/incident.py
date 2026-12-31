"""Incident management Pydantic schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5)
    severity: str = Field(default="medium", pattern="^(critical|high|medium|low)$")
    category: str | None = None


class IncidentUpdateRequest(BaseModel):
    status: str | None = Field(
        default=None, pattern="^(open|investigating|awaiting_approval|resolved|closed)$"
    )
    severity: str | None = Field(default=None, pattern="^(critical|high|medium|low)$")
    assigned_to: UUID | None = None


class IncidentOut(BaseModel):
    id: UUID
    organization_id: UUID
    title: str
    description: str
    severity: str
    status: str
    category: str | None = None
    assigned_to: UUID | None = None
    external_ticket_id: str | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class IncidentReportOut(BaseModel):
    id: UUID
    incident_id: UUID
    agent_run_id: UUID
    root_cause: str
    resolution_summary: str
    evidence_citations: list[dict[str, Any]]
    confidence_score: float
    report_markdown: str
    created_at: datetime
