"""Document ingestion and RAG search Pydantic schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class DocumentOut(BaseModel):
    id: UUID
    filename: str
    content_type: str
    file_size_bytes: int
    version: int
    status: str
    doc_type: str
    chunk_count: int
    error_message: str | None = None
    indexed_at: datetime | None = None
    created_at: datetime


class DocumentStatsOut(BaseModel):
    total_documents: int
    processing_documents: int
    indexed_documents: int
    failed_documents: int
    last_ingestion_at: datetime | None = None


class DocumentSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    doc_type: str | None = None


class RetrievedChunkOut(BaseModel):
    chunk_id: UUID
    document_id: UUID
    filename: str
    page_number: int | None = None
    content: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)
