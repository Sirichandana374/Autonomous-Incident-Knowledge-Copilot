"""FastAPI application for Ingestion Service with background RabbitMQ consumer."""

import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.consumer import start_consumer_loop
from app.processor import process_document
from shared.database.base import SessionLocal, get_db
from shared.schemas.common import HealthResponse, ReadyResponse
from shared.utilities.config import get_settings
from shared.utilities.logging import configure_logging
from shared.utilities.telemetry import init_telemetry

settings = get_settings()
configure_logging("ingestion-service", settings.log_level)
init_telemetry("ingestion-service", settings.otel_enabled)

_stop_event = threading.Event()


@asynccontextmanager
async def lifespan(app: FastAPI):
    thread = threading.Thread(target=start_consumer_loop, args=(_stop_event,), daemon=True)
    thread.start()
    yield
    _stop_event.set()


app = FastAPI(title="Ingestion Service", version="1.0.0", lifespan=lifespan)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="ingestion-service", timestamp=datetime.now(timezone.utc))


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
        service="ingestion-service",
        checks={"database": db_ok},
    )


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/internal/ingest/{document_id}")
def ingest_sync(document_id: UUID, db: Session = Depends(get_db)):
    """Internal HTTP endpoint for synchronous or fallback document ingestion."""
    try:
        count = process_document(db, document_id)
        return {"document_id": str(document_id), "status": "indexed", "chunk_count": count}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)
        ) from exc
