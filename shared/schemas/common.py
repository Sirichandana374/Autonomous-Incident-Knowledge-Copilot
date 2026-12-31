"""Common Pydantic schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str
    timestamp: datetime


class ReadyResponse(BaseModel):
    status: str
    service: str
    checks: dict[str, bool]


class ErrorResponse(BaseModel):
    error: str
    detail: Any = None
    correlation_id: str | None = None
