"""Initial schema with pgvector extension and all 18 platform tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-31
"""

from collections.abc import Sequence

from alembic import op

from shared.database import models  # noqa: F401
from shared.database.base import Base

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_doc_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops);"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_hist_incidents_embedding_hnsw "
        "ON historical_incidents USING hnsw (embedding vector_cosine_ops);"
    )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
