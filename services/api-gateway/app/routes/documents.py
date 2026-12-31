"""Document upload, listing, stats, deletion, and Hybrid RAG search proxy."""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import httpx
import pika
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, get_correlation_id, require_permissions
from shared.database.base import get_db
from shared.database.models import AuditLog, Document, DocumentChunk
from shared.schemas.document import DocumentOut, DocumentSearchRequest, DocumentStatsOut
from shared.security.rbac import Permission
from shared.security.sanitization import sanitize_filename
from shared.utilities.config import get_settings

router = APIRouter(prefix="/api/v1/documents", tags=["Knowledge Base"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".json", ".csv"}
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


def _publish_upload_event(payload: dict) -> bool:
    settings = get_settings()
    try:
        params = pika.URLParameters(settings.rabbitmq_url)
        params.socket_timeout = 2
        connection = pika.BlockingConnection(params)
        channel = connection.channel()
        channel.exchange_declare(exchange="document.events", exchange_type="topic", durable=True)
        channel.basic_publish(
            exchange="document.events",
            routing_key="document.uploaded",
            body=json.dumps(payload),
            properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
        )
        connection.close()
        return True
    except Exception:
        return False


@router.post("/upload", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    doc_type: str = Form(default="runbook"),
    current_user: CurrentUser = Depends(require_permissions(Permission.DOC_UPLOAD)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    """Validate, deduplicate, store, and enqueue a document for asynchronous ingestion."""
    safe_name = sanitize_filename(file.filename or "document.txt")
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )

    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")
    if len(raw_bytes) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds 25 MB size limit",
        )

    sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
    existing = (
        db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.sha256_hash == sha256_hash,
            Document.is_deleted.is_(False),
        )
        .order_by(Document.version.desc())
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate document already indexed as '{existing.filename}' (id={existing.id})",
        )

    same_name_latest = (
        db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.filename == safe_name,
            Document.is_deleted.is_(False),
        )
        .order_by(Document.version.desc())
        .first()
    )
    next_version = (same_name_latest.version + 1) if same_name_latest else 1

    settings = get_settings()
    storage_dir = Path(settings.local_storage_path) / str(current_user.organization_id)
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_path = storage_dir / f"{sha256_hash[:12]}_{safe_name}"
    storage_path.write_bytes(raw_bytes)

    doc = Document(
        organization_id=current_user.organization_id,
        uploaded_by=current_user.id,
        filename=safe_name,
        content_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256_hash,
        storage_path=str(storage_path),
        version=next_version,
        status="pending",
        doc_type=doc_type,
        metadata_json={"original_filename": file.filename},
    )
    db.add(doc)
    db.add(
        AuditLog(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            correlation_id=get_correlation_id(request),
            action="document.uploaded",
            resource_type="document",
            resource_id=str(doc.id),
            details={"filename": safe_name, "size_bytes": len(raw_bytes)},
        )
    )
    db.commit()
    db.refresh(doc)

    published = _publish_upload_event(
        {
            "document_id": str(doc.id),
            "organization_id": str(doc.organization_id),
            "storage_path": doc.storage_path,
            "filename": doc.filename,
            "doc_type": doc.doc_type,
            "correlation_id": get_correlation_id(request),
        }
    )
    if not published:
        # Fallback: trigger ingestion HTTP endpoint asynchronously if RabbitMQ is unavailable
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                await client.post(
                    f"{settings.ingestion_service_url}/internal/ingest/{doc.id}",
                    headers={"X-Correlation-ID": get_correlation_id(request)},
                )
        except Exception:
            pass

    return DocumentOut(
        id=doc.id,
        filename=doc.filename,
        content_type=doc.content_type,
        file_size_bytes=doc.file_size_bytes,
        version=doc.version,
        status=doc.status,
        doc_type=doc.doc_type,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
        indexed_at=doc.indexed_at,
        created_at=doc.created_at,
    )


@router.get("/stats", response_model=DocumentStatsOut)
def get_document_stats(
    current_user: CurrentUser = Depends(require_permissions(Permission.DOC_READ)),
    db: Session = Depends(get_db),
) -> DocumentStatsOut:
    base = db.query(Document).filter(
        Document.organization_id == current_user.organization_id,
        Document.is_deleted.is_(False),
    )
    total = base.count()
    processing = base.filter(Document.status.in_(["pending", "processing"])).count()
    indexed = base.filter(Document.status == "indexed").count()
    failed = base.filter(Document.status == "failed").count()
    last_ts = (
        db.query(func.max(Document.indexed_at))
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.is_deleted.is_(False),
        )
        .scalar()
    )
    return DocumentStatsOut(
        total_documents=total,
        processing_documents=processing,
        indexed_documents=indexed,
        failed_documents=failed,
        last_ingestion_at=last_ts,
    )


@router.get("", response_model=list[DocumentOut])
def list_documents(
    doc_type: str | None = None,
    status_filter: str | None = None,
    current_user: CurrentUser = Depends(require_permissions(Permission.DOC_READ)),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    query = db.query(Document).filter(
        Document.organization_id == current_user.organization_id,
        Document.is_deleted.is_(False),
    )
    if doc_type:
        query = query.filter(Document.doc_type == doc_type)
    if status_filter:
        query = query.filter(Document.status == status_filter)
    docs = query.order_by(Document.created_at.desc()).all()
    return [
        DocumentOut(
            id=d.id,
            filename=d.filename,
            content_type=d.content_type,
            file_size_bytes=d.file_size_bytes,
            version=d.version,
            status=d.status,
            doc_type=d.doc_type,
            chunk_count=d.chunk_count,
            error_message=d.error_message,
            indexed_at=d.indexed_at,
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(
    doc_id: UUID,
    current_user: CurrentUser = Depends(require_permissions(Permission.DOC_READ)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    doc = (
        db.query(Document)
        .filter(
            Document.id == doc_id,
            Document.organization_id == current_user.organization_id,
            Document.is_deleted.is_(False),
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentOut(
        id=doc.id,
        filename=doc.filename,
        content_type=doc.content_type,
        file_size_bytes=doc.file_size_bytes,
        version=doc.version,
        status=doc.status,
        doc_type=doc.doc_type,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
        indexed_at=doc.indexed_at,
        created_at=doc.created_at,
    )


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    doc_id: UUID,
    request: Request,
    current_user: CurrentUser = Depends(require_permissions(Permission.DOC_DELETE)),
    db: Session = Depends(get_db),
) -> None:
    doc = (
        db.query(Document)
        .filter(
            Document.id == doc_id,
            Document.organization_id == current_user.organization_id,
            Document.is_deleted.is_(False),
        )
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    doc.is_deleted = True
    doc.updated_at = datetime.now(timezone.utc)
    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()
    if os.path.exists(doc.storage_path):
        try:
            os.remove(doc.storage_path)
        except OSError:
            pass
    db.add(
        AuditLog(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            correlation_id=get_correlation_id(request),
            action="document.deleted",
            resource_type="document",
            resource_id=str(doc.id),
        )
    )
    db.commit()


@router.post("/search")
async def search_documents(
    payload: DocumentSearchRequest,
    request: Request,
    current_user: CurrentUser = Depends(require_permissions(Permission.DOC_READ)),
):
    """Proxy hybrid RAG search to Agent Orchestrator's retrieval service."""
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.agent_orchestrator_url}/internal/rag/search",
                json={
                    "query": payload.query,
                    "top_k": payload.top_k,
                    "doc_type": payload.doc_type,
                    "organization_id": str(current_user.organization_id),
                },
                headers={"X-Correlation-ID": get_correlation_id(request)},
            )
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Retrieval service unavailable: {exc}",
        ) from exc
