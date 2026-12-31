"""Read-Only Database Reader MCP Server using official Python MCP SDK (FastMCP)."""

import os

from mcp.server.fastmcp import FastMCP
from sqlalchemy import create_engine, text

from shared.security.sanitization import validate_read_only_sql

DB_READONLY_URL = os.getenv(
    "DATABASE_READONLY_URL",
    os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://copilot_user:copilot_dev_password@postgres:5432/incident_copilot",
    ),
)

engine = create_engine(DB_READONLY_URL, pool_pre_ping=True)
mcp = FastMCP("mcp-database-reader", host="0.0.0.0", port=8013)


@mcp.tool()
def get_database_schema(table_name: str | None = None) -> dict:
    """Inspect public PostgreSQL table and column metadata (READ-ONLY)."""
    sql = text(
        """
        SELECT table_name, column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND (:tbl IS NULL OR table_name = :tbl)
        ORDER BY table_name, ordinal_position
        LIMIT 200
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"tbl": table_name}).mappings().all()
    return {"columns": [dict(r) for r in rows]}


@mcp.tool()
def execute_read_only_query(query: str) -> dict:
    """Execute a strictly validated single-statement SELECT/WITH/EXPLAIN query with 5s timeout."""
    is_valid, reason = validate_read_only_sql(query)
    if not is_valid:
        return {"status": "rejected", "error": reason}

    with engine.connect() as conn:
        conn.execute(text("SET LOCAL statement_timeout = 5000"))
        rows = conn.execute(text(query)).mappings().fetchmany(100)
    return {"status": "ok", "row_count": len(rows), "rows": [dict(r) for r in rows]}


@mcp.tool()
def get_table_statistics() -> dict:
    """Return approximate row counts and sizes for public tables."""
    sql = text(
        """
        SELECT relname AS table_name, n_live_tup AS estimated_rows
        FROM pg_stat_user_tables
        ORDER BY n_live_tup DESC
        LIMIT 50
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()
    return {"tables": [dict(r) for r in rows]}


@mcp.tool()
def inspect_database_health() -> dict:
    """Check active connections, waiting locks, and database ping."""
    sql = text(
        """
        SELECT
            count(*) AS total_connections,
            count(*) FILTER (WHERE state = 'active') AS active_connections,
            count(*) FILTER (WHERE wait_event_type = 'Lock') AS lock_waiting
        FROM pg_stat_activity
        """
    )
    with engine.connect() as conn:
        row = conn.execute(sql).mappings().first()
    return {"status": "healthy", "metrics": dict(row) if row else {}}


if __name__ == "__main__":
    mcp.run(transport="sse")
