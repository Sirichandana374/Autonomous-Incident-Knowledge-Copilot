"""Idempotent document ingestion processor storing pgvector + TSVECTOR chunks."""

import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.chunker import semantic_chunk_segments
from app.extractor import extract_segments
from shared.database.models import Document, DocumentChunk
from shared.rag.embeddings import get_embedding_service

logger = logging.getLogger("ingestion-service")


def process_document(db: Session, document_id: UUID) -> int:
    """Extract, chunk, embed, and index a document idempotently."""
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.is_deleted.is_(False))
        .first()
    )
    if not doc:
        raise ValueError(f"Document {document_id} not found")

    if doc.status == "indexed":
        logger.info("Document %s already indexed; skipping duplicate work.", document_id)
        return doc.chunk_count

    doc.status = "processing"
    doc.error_message = None
    db.commit()

    try:
        segments = extract_segments(doc.storage_path)
        chunks = semantic_chunk_segments(segments)
        if not chunks:
            raise ValueError("No extractable text found in document")

        embedder = get_embedding_service()
        vectors = embedder.embed_texts([c.content for c in chunks])

        # Idempotency: clear any partial chunks from a prior failed attempt
        db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete()

        for chunk, vector in zip(chunks, vectors, strict=False):
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    organization_id=doc.organization_id,
                    chunk_index=chunk.chunk_index,
                    page_number=chunk.page_number,
                    content=chunk.content,
                    tsv=func.to_tsvector("english", chunk.content),
                    embedding=vector,
                    metadata_json={
                        **chunk.metadata,
                        "filename": doc.filename,
                        "doc_type": doc.doc_type,
                    },
                )
            )

        doc.status = "indexed"
        doc.chunk_count = len(chunks)
        doc.indexed_at = datetime.now(UTC)
        db.commit()
        logger.info("Indexed document %s (%d chunks)", doc.id, len(chunks))
        return len(chunks)
    except Exception as exc:
        db.rollback()
        doc = db.query(Document).filter(Document.id == document_id).first()
        if doc:
            doc.status = "failed"
            doc.error_message = str(exc)[:1000]
            db.commit()
        logger.exception("Failed to ingest document %s", document_id)
        raise
