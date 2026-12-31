"""Mocked Enterprise Ticketing Service (Jira/ServiceNow compatible interface)."""

from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel

from shared.schemas.common import HealthResponse, ReadyResponse
from shared.utilities.config import get_settings
from shared.utilities.logging import configure_logging

settings = get_settings()
configure_logging("ticket-service", settings.log_level)

app = FastAPI(title="Ticket Service", version="1.0.0")

_tickets: dict[str, dict] = {}
_lock = Lock()


class TicketCreate(BaseModel):
    title: str
    description: str
    severity: str = "medium"
    organization_id: str
    incident_id: str | None = None


class TicketUpdate(BaseModel):
    status: str | None = None
    severity: str | None = None
    summary: str | None = None


class TicketAssign(BaseModel):
    assignee: str


class TicketComment(BaseModel):
    author: str = "ai-copilot"
    comment: str


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="ticket-service", timestamp=datetime.now(timezone.utc))


@app.get("/ready", response_model=ReadyResponse)
def ready() -> ReadyResponse:
    return ReadyResponse(status="ready", service="ticket-service", checks={"store": True})


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/tickets", status_code=status.HTTP_201_CREATED)
def create_ticket(payload: TicketCreate) -> dict:
    with _lock:
        ticket_id = f"INC-{1000 + len(_tickets) + 1}"
        now = datetime.now(timezone.utc).isoformat()
        ticket = {
            "ticket_id": ticket_id,
            "id": str(uuid4()),
            "title": payload.title,
            "description": payload.description,
            "severity": payload.severity,
            "status": "open",
            "assignee": None,
            "organization_id": payload.organization_id,
            "incident_id": payload.incident_id,
            "comments": [],
            "created_at": now,
            "updated_at": now,
        }
        _tickets[ticket_id] = ticket
        return ticket


@app.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str) -> dict:
    ticket = _tickets.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
    return ticket


@app.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: str, payload: TicketUpdate) -> dict:
    with _lock:
        ticket = _tickets.get(ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
        if payload.status:
            ticket["status"] = payload.status
        if payload.severity:
            ticket["severity"] = payload.severity
        if payload.summary:
            ticket["description"] = payload.summary
        ticket["updated_at"] = datetime.now(timezone.utc).isoformat()
        return ticket


@app.post("/tickets/{ticket_id}/assign")
def assign_ticket(ticket_id: str, payload: TicketAssign) -> dict:
    with _lock:
        ticket = _tickets.get(ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
        ticket["assignee"] = payload.assignee
        ticket["updated_at"] = datetime.now(timezone.utc).isoformat()
        return ticket


@app.post("/tickets/{ticket_id}/comments")
def add_comment(ticket_id: str, payload: TicketComment) -> dict:
    with _lock:
        ticket = _tickets.get(ticket_id)
        if not ticket:
            raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found")
        ticket["comments"].append(
            {
                "author": payload.author,
                "comment": payload.comment,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        ticket["updated_at"] = datetime.now(timezone.utc).isoformat()
        return ticket
