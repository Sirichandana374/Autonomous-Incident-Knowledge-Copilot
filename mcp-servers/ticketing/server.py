"""Ticketing MCP Server using official Python MCP SDK (FastMCP)."""

import os

import httpx
from mcp.server.fastmcp import FastMCP

TICKET_SERVICE_URL = os.getenv("TICKET_SERVICE_URL", "http://ticket-service:8004")

mcp = FastMCP("mcp-ticketing", host="0.0.0.0", port=8011)


@mcp.tool()
def create_ticket(
    title: str,
    description: str,
    severity: str = "medium",
    organization_id: str = "default",
    incident_id: str | None = None,
) -> dict:
    """Create a new incident ticket in the ticketing system (WRITE operation)."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.post(
            f"{TICKET_SERVICE_URL}/tickets",
            json={
                "title": title,
                "description": description,
                "severity": severity,
                "organization_id": organization_id,
                "incident_id": incident_id,
            },
        )
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def get_ticket(ticket_id: str) -> dict:
    """Retrieve full ticket details by ticket ID (READ operation)."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(f"{TICKET_SERVICE_URL}/tickets/{ticket_id}")
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def update_ticket(
    ticket_id: str,
    status: str | None = None,
    severity: str | None = None,
    summary: str | None = None,
) -> dict:
    """Update ticket status, severity, or summary (WRITE operation)."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.patch(
            f"{TICKET_SERVICE_URL}/tickets/{ticket_id}",
            json={"status": status, "severity": severity, "summary": summary},
        )
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def assign_ticket(ticket_id: str, assignee: str) -> dict:
    """Assign a ticket to an on-call engineer (WRITE operation)."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.post(
            f"{TICKET_SERVICE_URL}/tickets/{ticket_id}/assign",
            json={"assignee": assignee},
        )
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def add_ticket_comment(ticket_id: str, comment: str, author: str = "ai-copilot") -> dict:
    """Add an investigation note or comment to an existing ticket (WRITE operation)."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.post(
            f"{TICKET_SERVICE_URL}/tickets/{ticket_id}/comments",
            json={"author": author, "comment": comment},
        )
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def get_ticket_status(ticket_id: str) -> dict:
    """Return current status and assignee of a ticket (READ operation)."""
    ticket = get_ticket(ticket_id)
    return {
        "ticket_id": ticket["ticket_id"],
        "status": ticket["status"],
        "severity": ticket["severity"],
        "assignee": ticket.get("assignee"),
    }


if __name__ == "__main__":
    mcp.run(transport="sse")
