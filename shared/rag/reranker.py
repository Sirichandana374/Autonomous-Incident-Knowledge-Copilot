"""CPU-compatible Cross-Encoder reranker with lexical fallback."""

import re
from functools import lru_cache

from shared.rag.hybrid_retriever import CandidateChunk
from shared.utilities.config import get_settings


class CrossEncoderReranker:
    """Rerank top RRF candidates (e.g. 20 -> 5) using a Cross-Encoder on CPU."""

    def __init__(self, model_name: str, use_local: bool = True) -> None:
        self.model_name = model_name
        self.use_local = use_local
        self._model = None

    def _load_model(self):
        if self._model is None and self.use_local:
            try:
                from sentence_transformers import CrossEncoder

                self._model = CrossEncoder(self.model_name, device="cpu")
            except Exception:
                self._model = False
        return self._model

    def rerank(
        self,
        query: str,
        candidates: list[CandidateChunk],
        top_k: int = 5,
    ) -> list[CandidateChunk]:
        if not candidates:
            return []

        model = self._load_model()
        if model and model is not False:
            pairs = [(query, c.content) for c in candidates]
            scores = model.predict(pairs)
            for cand, score in zip(candidates, scores, strict=False):
                cand.rerank_score = float(score)
        else:
            q_terms = set(re.findall(r"[a-z0-9_]+", query.lower()))
            for cand in candidates:
                d_terms = set(re.findall(r"[a-z0-9_]+", cand.content.lower()))
                overlap = len(q_terms & d_terms) / max(len(q_terms), 1)
                cand.rerank_score = overlap + cand.rrf_score

        ranked = sorted(candidates, key=lambda c: c.rerank_score, reverse=True)
        return ranked[:top_k]


@lru_cache
def get_reranker() -> CrossEncoderReranker:
    settings = get_settings()
    return CrossEncoderReranker(
        model_name=settings.reranker_model,
        use_local=settings.use_local_embeddings,
    )
