"""Hybrid Retrieval (Dense pgvector + BM25 Keyword + Reciprocal Rank Fusion)."""

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from shared.rag.embeddings import get_embedding_service


@dataclass
class CandidateChunk:
    chunk_id: str
    document_id: str
    filename: str
    page_number: int | None
    content: str
    metadata: dict = field(default_factory=dict)
    dense_score: float = 0.0
    bm25_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0


def reciprocal_rank_fusion(
    dense_ranked: list[CandidateChunk],
    keyword_ranked: list[CandidateChunk],
    k: int = 60,
    top_n: int = 20,
) -> list[CandidateChunk]:
    """Fuse dense and keyword ranked lists using Reciprocal Rank Fusion (RRF)."""
    by_id: dict[str, CandidateChunk] = {}

    for rank, item in enumerate(dense_ranked, start=1):
        entry = by_id.setdefault(item.chunk_id, item)
        entry.dense_score = item.dense_score
        entry.rrf_score += 1.0 / (k + rank)

    for rank, item in enumerate(keyword_ranked, start=1):
        entry = by_id.setdefault(item.chunk_id, item)
        entry.bm25_score = item.bm25_score
        entry.rrf_score += 1.0 / (k + rank)

    fused = sorted(by_id.values(), key=lambda c: c.rrf_score, reverse=True)
    return fused[:top_n]


def bm25_score_documents(query: str, corpus: list[str], k1: float = 1.5, b: float = 0.75) -> list[float]:
    """Pure-Python BM25 scoring over a list of text chunks (useful for in-memory & tests)."""
    if not corpus:
        return []
    def tokenize(s):
        return re.findall(r"[a-z0-9_]+", s.lower())
    docs_tokens = [tokenize(doc) for doc in corpus]
    avg_len = sum(len(d) for d in docs_tokens) / max(len(docs_tokens), 1)
    n_docs = len(docs_tokens)

    df: Counter[str] = Counter()
    for tokens in docs_tokens:
        for term in set(tokens):
            df[term] += 1

    query_terms = tokenize(query)
    scores: list[float] = []
    for tokens in docs_tokens:
        tf = Counter(tokens)
        doc_len = len(tokens)
        score = 0.0
        for term in query_terms:
            if term not in tf:
                continue
            idf = math.log((n_docs - df[term] + 0.5) / (df[term] + 0.5) + 1.0)
            freq = tf[term]
            denom = freq + k1 * (1.0 - b + b * (doc_len / max(avg_len, 1.0)))
            score += idf * ((freq * (k1 + 1.0)) / max(denom, 1e-9))
        scores.append(score)
    return scores


class HybridRetriever:
    """Tenant-isolated hybrid retriever combining pgvector dense search and PostgreSQL FTS/BM25."""

    def retrieve_candidates(
        self,
        db: Session,
        organization_id: UUID,
        query: str,
        doc_type: str | None = None,
        candidate_limit: int = 20,
    ) -> list[CandidateChunk]:
        embedder = get_embedding_service()
        query_vec = embedder.embed_query(query)
        vec_literal = "[" + ",".join(f"{x:.6f}" for x in query_vec) + "]"

        type_filter = "AND d.doc_type = :doc_type" if doc_type else ""
        params = {
            "org_id": str(organization_id),
            "vec": vec_literal,
            "query": query,
            "limit": candidate_limit,
        }
        if doc_type:
            params["doc_type"] = doc_type

        dense_sql = text(
            f"""
            SELECT dc.id::text AS chunk_id, dc.document_id::text AS document_id,
                   d.filename, dc.page_number, dc.content, dc.metadata_json,
                   1.0 - (dc.embedding <=> CAST(:vec AS vector)) AS dense_score
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            WHERE dc.organization_id = :org_id
              AND d.is_deleted = FALSE
              AND d.status = 'indexed'
              {type_filter}
            ORDER BY dc.embedding <=> CAST(:vec AS vector)
            LIMIT :limit
            """
        )

        keyword_sql = text(
            f"""
            SELECT dc.id::text AS chunk_id, dc.document_id::text AS document_id,
                   d.filename, dc.page_number, dc.content, dc.metadata_json,
                   ts_rank_cd(dc.tsv, plainto_tsquery('english', :query)) AS bm25_score
            FROM document_chunks dc
            JOIN documents d ON d.id = dc.document_id
            WHERE dc.organization_id = :org_id
              AND d.is_deleted = FALSE
              AND d.status = 'indexed'
              AND dc.tsv @@ plainto_tsquery('english', :query)
              {type_filter}
            ORDER BY bm25_score DESC
            LIMIT :limit
            """
        )

        dense_rows = db.execute(dense_sql, params).mappings().all()
        keyword_rows = db.execute(keyword_sql, params).mappings().all()

        dense_list = [
            CandidateChunk(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                filename=r["filename"],
                page_number=r["page_number"],
                content=r["content"],
                metadata=r["metadata_json"] or {},
                dense_score=float(r["dense_score"] or 0.0),
            )
            for r in dense_rows
        ]
        keyword_list = [
            CandidateChunk(
                chunk_id=r["chunk_id"],
                document_id=r["document_id"],
                filename=r["filename"],
                page_number=r["page_number"],
                content=r["content"],
                metadata=r["metadata_json"] or {},
                bm25_score=float(r["bm25_score"] or 0.0),
            )
            for r in keyword_rows
        ]

        return reciprocal_rank_fusion(dense_list, keyword_list, top_n=candidate_limit)
