"""Agent orchestration and MCP tool schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class InvestigationStartRequest(BaseModel):
    incident_id: UUID
    organization_id: UUID
    title: str
    description: str
    severity: str = "medium"
    correlation_id: str = "-"


class InvestigationResumeRequest(BaseModel):
    approval_request_id: UUID
    decision: str
    comment: str = ""
    modified_args: dict[str, Any] | None = None


class AgentRunOut(BaseModel):
    id: UUID
    incident_id: UUID
    status: str
    current_node: str | None = None
    iteration_count: int
    error_message: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ToolInvocationRequest(BaseModel):
    agent_run_id: UUID
    organization_id: UUID
    mcp_server: str
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    is_write_operation: bool = False
    approval_request_id: UUID | None = None
    correlation_id: str = "-"


class ToolInvocationResponse(BaseModel):
    status: str
    result: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0
    error: str | None = None
