"""MCP Tool Gateway: enforces approval validation, SQL guardrails, timeouts, and audit logs."""

import json
import time
from datetime import datetime, timezone

import httpx
from fastapi import Depends, FastAPI, HTTPException, Response, status
from mcp import ClientSession
from mcp.client.sse import sse_client
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

from shared.database.base import SessionLocal, get_db
from shared.database.models import ApprovalRequest, ToolExecution
from shared.schemas.agent import ToolInvocationRequest, ToolInvocationResponse
from shared.schemas.common import HealthResponse, ReadyResponse
from shared.security.sanitization import validate_read_only_sql
from shared.utilities.config import get_settings
from shared.utilities.logging import configure_logging

settings = get_settings()
configure_logging("tool-gateway", settings.log_level)

app = FastAPI(title="MCP Tool Gateway", version="1.0.0")

WRITE_TOOLS = {
    "create_ticket",
    "update_ticket",
    "assign_ticket",
    "add_ticket_comment",
    "restart_service",
}

ALLOWED_TOOLS_BY_SERVER = {
    "mcp-ticketing": {
        "create_ticket",
        "get_ticket",
        "update_ticket",
        "assign_ticket",
        "add_ticket_comment",
        "get_ticket_status",
    },
    "mcp-log-lookup": {
        "search_logs",
        "get_error_details",
        "get_service_health",
        "retrieve_recent_errors",
        "get_trace_details",
    },
    "mcp-database-reader": {
        "get_database_schema",
        "execute_read_only_query",
        "get_table_statistics",
        "inspect_database_health",
    },
}


def _mcp_url(server: str) -> str:
    mapping = {
        "mcp-ticketing": settings.mcp_ticketing_url,
        "mcp-log-lookup": settings.mcp_log_lookup_url,
        "mcp-database-reader": settings.mcp_db_reader_url,
    }
    return mapping[server]


async def _invoke_mcp_tool(server: str, tool_name: str, args: dict) -> dict:
    url = _mcp_url(server)
    async with sse_client(url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments=args)
            texts = [c.text for c in result.content if hasattr(c, "text")]
            joined = "\n".join(texts)
            try:
                return json.loads(joined)
            except Exception:
                return {"output": joined}


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="tool-gateway", timestamp=datetime.now(timezone.utc))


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
        service="tool-gateway",
        checks={"database": db_ok},
    )


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/internal/tools/invoke", response_model=ToolInvocationResponse)
async def invoke_tool(
    payload: ToolInvocationRequest,
    db: Session = Depends(get_db),
) -> ToolInvocationResponse:
    """Validate permissions/approvals, execute MCP tool with timeout, and audit-log."""
    allowed_tools = ALLOWED_TOOLS_BY_SERVER.get(payload.mcp_server)
    if not allowed_tools or payload.tool_name not in allowed_tools:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Tool '{payload.tool_name}' is not allowed on '{payload.mcp_server}'",
        )

    is_write = payload.is_write_operation or payload.tool_name in WRITE_TOOLS
    if is_write:
        if not payload.approval_request_id:
            db.add(
                ToolExecution(
                    agent_run_id=payload.agent_run_id,
                    organization_id=payload.organization_id,
                    mcp_server=payload.mcp_server,
                    tool_name=payload.tool_name,
                    input_args=payload.args,
                    output_result={"error": "Missing approval_request_id"},
                    status="blocked",
                    duration_ms=0,
                )
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Write tool execution requires an approved approval_request_id",
            )

        approval = (
            db.query(ApprovalRequest)
            .filter(
                ApprovalRequest.id == payload.approval_request_id,
                ApprovalRequest.organization_id == payload.organization_id,
            )
            .first()
        )
        if not approval or approval.status != "approved" or approval.tool_name != payload.tool_name:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Approval request is missing, unapproved, or does not match tool/tenant",
            )

    if payload.mcp_server == "mcp-database-reader" and payload.tool_name == "execute_read_only_query":
        ok, reason = validate_read_only_sql(str(payload.args.get("query", "")))
        if not ok:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=reason)

    start = time.perf_counter()
    exec_status = "success"
    result_data: dict = {}
    error_msg: str | None = None

    try:
        result_data = await _invoke_mcp_tool(payload.mcp_server, payload.tool_name, payload.args)
    except httpx.TimeoutException:
        exec_status = "timeout"
        error_msg = "MCP tool execution timed out"
    except Exception as exc:
        exec_status = "error"
        error_msg = str(exc)

    duration_ms = int((time.perf_counter() - start) * 1000)
    db.add(
        ToolExecution(
            agent_run_id=payload.agent_run_id,
            organization_id=payload.organization_id,
            mcp_server=payload.mcp_server,
            tool_name=payload.tool_name,
            input_args=payload.args,
            output_result=result_data if exec_status == "success" else {"error": error_msg},
            status=exec_status,
            duration_ms=duration_ms,
            approval_request_id=payload.approval_request_id,
        )
    )
    db.commit()

    return ToolInvocationResponse(
        status=exec_status,
        result=result_data,
        duration_ms=duration_ms,
        error=error_msg,
    )
