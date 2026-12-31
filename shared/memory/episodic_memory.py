"""PostgreSQL + pgvector Episodic Memory for historical incident retrieval."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from shared.database.models import HistoricalIncident
from shared.rag.embeddings import get_embedding_service


class EpisodicMemory:
    """Tenant-isolated episodic memory storing and retrieving resolved historical incidents."""

    def search_similar(
        self,
        db: Session,
        organization_id: UUID,
        query: str,
        category: str | None = None,
        limit: int = 3,
    ) -> list[dict]:
        embedder = get_embedding_service()
        vec = embedder.embed_query(query)
        vec_literal = "[" + ",".join(f"{x:.6f}" for x in vec) + "]"

        cat_clause = "AND category = :category" if category else ""
        params = {"org_id": str(organization_id), "vec": vec_literal, "limit": limit}
        if category:
            params["category"] = category

        sql = text(
            f"""
            SELECT id::text, title, symptoms, root_cause, applied_resolution, severity, category,
                   1.0 - (embedding <=> CAST(:vec AS vector)) AS similarity
            FROM historical_incidents
            WHERE organization_id = :org_id
              {cat_clause}
            ORDER BY embedding <=> CAST(:vec AS vector)
            LIMIT :limit
            """
        )
        rows = db.execute(sql, params).mappings().all()
        return [dict(r) for r in rows]

    def record_resolution(
        self,
        db: Session,
        organization_id: UUID,
        title: str,
        symptoms: str,
        root_cause: str,
        applied_resolution: str,
        severity: str = "medium",
        category: str = "unknown",
        source_incident_id: UUID | None = None,
    ) -> HistoricalIncident:
        embedder = get_embedding_service()
        vec = embedder.embed_query(f"{title}\n{symptoms}\n{root_cause}")
        entry = HistoricalIncident(
            organization_id=organization_id,
            source_incident_id=source_incident_id,
            title=title,
            symptoms=symptoms,
            root_cause=root_cause,
            applied_resolution=applied_resolution,
            severity=severity,
            category=category,
            embedding=vec,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        return entry
