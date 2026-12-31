"""Shared CPU-friendly embedding generator with deterministic lightweight fallback."""

import hashlib
import math
from functools import lru_cache

from shared.utilities.config import get_settings


class EmbeddingService:
    """Generate 384-d normalized embeddings via SentenceTransformers or deterministic fallback."""

    def __init__(self, model_name: str, dimension: int = 384, use_local: bool = True) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self.use_local = use_local
        self._model = None

    def _load_model(self):
        if self._model is None and self.use_local:
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(self.model_name, device="cpu")
            except Exception:
                self._model = False
        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load_model()
        if model and model is not False:
            vectors = model.encode(texts, normalize_embeddings=True)
            return [vec.tolist() for vec in vectors]
        return [self._deterministic_vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    def _deterministic_vector(self, text: str) -> list[float]:
        """Hash-based normalized vector fallback for offline/unit-test environments."""
        vec = [0.0] * self.dimension
        for token in text.lower().split():
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "big") % self.dimension
            sign = 1.0 if digest[2] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


@lru_cache
def get_embedding_service() -> EmbeddingService:
    settings = get_settings()
    return EmbeddingService(
        model_name=settings.embedding_model,
        dimension=settings.embedding_dimension,
        use_local=settings.use_local_embeddings,
    )
