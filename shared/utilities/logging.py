"""Structured JSON logging with correlation ID propagation and secret redaction."""

import contextvars
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

correlation_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default="-"
)

_SENSITIVE_PATTERN = re.compile(
    r"(?i)(password|secret|token|api_key|authorization|bearer)\s*[:=]\s*['\"]?([^\s,'\"]+)"
)


def mask_secrets(value: str) -> str:
    """Redact potential secret values from log strings."""
    return _SENSITIVE_PATTERN.sub(r"\1=***REDACTED***", value)


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON objects."""

    def __init__(self, service_name: str) -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": self.service_name,
            "correlation_id": correlation_id_ctx.get(),
            "logger": record.name,
            "message": mask_secrets(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = mask_secrets(self.formatException(record.exc_info))
        if hasattr(record, "extra_data") and isinstance(record.extra_data, dict):
            payload["extra"] = record.extra_data
        return json.dumps(payload, default=str)


def configure_logging(service_name: str, level: str = "INFO") -> logging.Logger:
    """Configure root and service loggers to emit structured JSON."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter(service_name))

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    return logging.getLogger(service_name)
