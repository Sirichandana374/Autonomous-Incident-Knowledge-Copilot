"""Typed LangGraph state for Autonomous Incident Investigation."""

import operator
from typing import Annotated, Any, TypedDict


class IncidentAgentState(TypedDict, total=False):
    run_id: str
    incident_id: str
    organization_id: str
    correlation_id: str
    incident_title: str
    incident_description: str
    severity: str
    intent_category: str
    search_queries: list[str]
    retrieved_docs: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    log_findings: list[dict[str, Any]]
    historical_matches: list[dict[str, Any]]
    root_cause: str
    confidence_score: float
    recommended_resolution: str
    selected_tool: dict[str, Any] | None
    approval_request_id: str | None
    approval_status: str | None  # pending | approved | rejected | modification_requested
    approval_comment: str | None
    execution_result: dict[str, Any] | None
    verification_passed: bool
    final_report: str
    iteration_count: int
    max_iterations: int
    paused_for_approval: bool
    errors: Annotated[list[str], operator.add]
