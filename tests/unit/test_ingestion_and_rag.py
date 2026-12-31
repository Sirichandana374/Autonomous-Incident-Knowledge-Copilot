"""Unit tests for document ingestion, chunking, hybrid RAG, RRF, reranking, and evaluation."""

import importlib.util
from pathlib import Path

from shared.rag.context_builder import build_rag_context
from shared.rag.embeddings import EmbeddingService
from shared.rag.evaluator import (
    evaluate_rag_response,
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
)
from shared.rag.hybrid_retriever import (
    CandidateChunk,
    bm25_score_documents,
    reciprocal_rank_fusion,
)
from shared.rag.reranker import CrossEncoderReranker


def _load_ingestion_module(module_name: str, rel_path: str):
    path = Path(__file__).resolve().parents[2] / rel_path
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def test_text_extraction_and_semantic_chunking(tmp_path: Path):
    import sys

    ing_app_dir = str(Path(__file__).resolve().parents[2] / "services" / "ingestion-service")
    if ing_app_dir in sys.path:
        sys.path.remove(ing_app_dir)
    sys.path.insert(0, ing_app_dir)
    for key in list(sys.modules.keys()):
        if key == "app" or key.startswith("app."):
            del sys.modules[key]

    from app.chunker import semantic_chunk_segments
    from app.extractor import extract_segments

    md_file = tmp_path / "auth_runbook.md"
    md_file.write_text(
        "# Auth Runbook\n\nWhen API returns HTTP 500 on /login, check Redis session store. "
        "Verify JWT_SECRET_KEY matches across pods. Restart auth-api if pool is exhausted.",
        encoding="utf-8",
    )
    segments = extract_segments(str(md_file))
    assert len(segments) == 1
    assert segments[0].page_number == 1

    chunks = semantic_chunk_segments(segments, max_chars=90, overlap_chars=20)
    assert len(chunks) >= 2
    assert all(c.page_number == 1 for c in chunks)


def test_deterministic_embeddings_and_bm25_rrf():
    embedder = EmbeddingService(model_name="mock", dimension=384, use_local=False)
    vecs = embedder.embed_texts(["Redis connection refused", "Database pool exhausted"])
    assert len(vecs) == 2
    assert len(vecs[0]) == 384

    corpus = [
        "Authentication API HTTP 500 caused by Redis timeout",
        "PostgreSQL vacuum tuning guide",
        "JWT token expiration and refresh flow",
    ]
    bm25_scores = bm25_score_documents("Authentication API HTTP 500", corpus)
    assert bm25_scores[0] > bm25_scores[1]

    c1 = CandidateChunk(chunk_id="c1", document_id="d1", filename="auth.md", page_number=1, content=corpus[0], dense_score=0.9)
    c2 = CandidateChunk(chunk_id="c2", document_id="d2", filename="pg.md", page_number=2, content=corpus[1], dense_score=0.4)
    fused = reciprocal_rank_fusion([c1, c2], [c1], top_n=5)
    assert fused[0].chunk_id == "c1"
    assert fused[0].rrf_score > fused[1].rrf_score


def test_reranker_context_builder_and_eval_metrics():
    c1 = CandidateChunk(chunk_id="c1", document_id="d1", filename="auth.md", page_number=1, content="HTTP 500 login error due to Redis")
    c2 = CandidateChunk(chunk_id="c2", document_id="d2", filename="net.md", page_number=3, content="DNS latency troubleshooting")

    reranker = CrossEncoderReranker(model_name="mock", use_local=False)
    top = reranker.rerank("HTTP 500 login Redis", [c2, c1], top_k=1)
    assert len(top) == 1
    assert top[0].chunk_id == "c1"

    ctx, citations = build_rag_context(top, historical_incidents=[{"title": "Past Redis 500", "severity": "high", "root_cause": "OOM", "applied_resolution": "Increased maxmemory"}])
    assert "<untrusted_document_content" in ctx
    assert len(citations) == 1
    assert citations[0]["filename"] == "auth.md"

    assert recall_at_k(["c1", "c2"], {"c1", "c3"}, k=2) == 0.5
    assert precision_at_k(["c1", "c2"], {"c1"}, k=2) == 0.5
    assert mean_reciprocal_rank([(["c2", "c1"], {"c1"})]) == 0.5

    eval_scores = evaluate_rag_response("HTTP 500 login Redis", "HTTP 500 login error caused by Redis", [c1.content])
    assert eval_scores["faithfulness"] > 0.5
