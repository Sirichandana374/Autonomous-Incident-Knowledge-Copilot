"""Redis-backed Semantic Cache with tenant isolation and similarity thresholding."""

import json
import math
from uuid import UUID

import redis

from shared.rag.embeddings import get_embedding_service
from shared.utilities.config import get_settings


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a)) or 1.0
    norm_b = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (norm_a * norm_b)


class SemanticCache:
    """Tenant-aware semantic cache storing prompt embeddings and LLM responses in Redis."""

    def __init__(self) -> None:
        settings = get_settings()
        self.ttl = settings.semantic_cache_ttl_seconds
        self.threshold = settings.semantic_cache_similarity_threshold
        self._mem_entries: dict[str, list[dict]] = {}
        self.hits = 0
        self.misses = 0

    def _client(self) -> redis.Redis | None:
        try:
            r = redis.Redis.from_url(get_settings().redis_url, decode_responses=True, socket_timeout=1.0)
            r.ping()
            return r
        except Exception:
            return None

    @staticmethod
    def _ns_key(organization_id: UUID | str) -> str:
        return f"sc:{organization_id}:entries"

    def lookup(self, organization_id: UUID | str, query: str) -> str | None:
        embedder = get_embedding_service()
        q_vec = embedder.embed_query(query)
        ns_key = self._ns_key(organization_id)

        client = self._client()
        if client:
            raw_items = client.lrange(ns_key, 0, 49)
            entries = [json.loads(x) for x in raw_items]
        else:
            entries = self._mem_entries.get(ns_key, [])

        best_score = 0.0
        best_response: str | None = None
        for entry in entries:
            score = _cosine_similarity(q_vec, entry["embedding"])
            if score >= self.threshold and score > best_score:
                best_score = score
                best_response = entry["response"]

        if best_response is not None:
            self.hits += 1
            return best_response
        self.misses += 1
        return None

    def store(self, organization_id: UUID | str, query: str, response: str) -> None:
        embedder = get_embedding_service()
        q_vec = embedder.embed_query(query)
        ns_key = self._ns_key(organization_id)
        payload = {"query": query, "embedding": q_vec, "response": response}

        client = self._client()
        if client:
            client.lpush(ns_key, json.dumps(payload))
            client.ltrim(ns_key, 0, 49)
            client.expire(ns_key, self.ttl)
        else:
            items = self._mem_entries.setdefault(ns_key, [])
            items.insert(0, payload)
            self._mem_entries[ns_key] = items[:50]

    def invalidate(self, organization_id: UUID | str) -> None:
        ns_key = self._ns_key(organization_id)
        client = self._client()
        if client:
            client.delete(ns_key)
        else:
            self._mem_entries.pop(ns_key, None)
