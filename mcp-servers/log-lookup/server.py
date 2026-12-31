"""Log Lookup MCP Server using official Python MCP SDK (FastMCP)."""

import os

import httpx
from mcp.server.fastmcp import FastMCP

LOG_SERVICE_URL = os.getenv("LOG_SERVICE_URL", "http://log-service:8005")

mcp = FastMCP("mcp-log-lookup", host="0.0.0.0", port=8012)


@mcp.tool()
def search_logs(
    query: str,
    service: str | None = None,
    level: str | None = None,
    limit: int = 10,
) -> dict:
    """Search structured application logs by keyword, service, and severity level."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(
            f"{LOG_SERVICE_URL}/logs/search",
            params={"q": query, "service": service, "level": level, "limit": limit},
        )
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def get_error_details(error_id: str) -> dict:
    """Fetch detailed stack trace / context for a specific error ID or error code."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(f"{LOG_SERVICE_URL}/logs/errors/{error_id}")
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def get_service_health(service_name: str) -> dict:
    """Inspect recent error counts and health status for a microservice."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(f"{LOG_SERVICE_URL}/logs/services/{service_name}/health")
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def retrieve_recent_errors(limit: int = 10) -> dict:
    """Retrieve the most recent ERROR and CRITICAL log entries across services."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(f"{LOG_SERVICE_URL}/logs/errors/recent", params={"limit": limit})
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def get_trace_details(trace_id: str) -> dict:
    """Retrieve distributed trace spans associated with a trace_id."""
    with httpx.Client(timeout=5.0) as client:
        resp = client.get(f"{LOG_SERVICE_URL}/logs/traces/{trace_id}")
        resp.raise_for_status()
        return resp.json()


if __name__ == "__main__":
    mcp.run(transport="sse")
