"""Redis-backed Working Memory with TTL and tenant isolation."""

import json
from typing import Any
from uuid import UUID

import redis

from shared.utilities.config import get_settings


class WorkingMemory:
    """Ephemeral working memory for active incident investigations."""

    def __init__(self, ttl_seconds: int = 3600) -> None:
        self.ttl_seconds = ttl_seconds
        self._mem_fallback: dict[str, str] = {}

    def _client(self) -> redis.Redis | None:
        try:
            r = redis.Redis.from_url(get_settings().redis_url, decode_responses=True, socket_timeout=1.0)
            r.ping()
            return r
        except Exception:
            return None

    @staticmethod
    def _key(organization_id: UUID | str, run_id: UUID | str) -> str:
        return f"wm:{organization_id}:{run_id}"

    def save_context(self, organization_id: UUID | str, run_id: UUID | str, data: dict[str, Any]) -> None:
        key = self._key(organization_id, run_id)
        serialized = json.dumps(data, default=str)
        client = self._client()
        if client:
            client.setex(key, self.ttl_seconds, serialized)
        else:
            self._mem_fallback[key] = serialized

    def load_context(self, organization_id: UUID | str, run_id: UUID | str) -> dict[str, Any]:
        key = self._key(organization_id, run_id)
        client = self._client()
        raw = client.get(key) if client else self._mem_fallback.get(key)
        if not raw:
            return {}
        return json.loads(raw)

    def clear_context(self, organization_id: UUID | str, run_id: UUID | str) -> None:
        key = self._key(organization_id, run_id)
        client = self._client()
        if client:
            client.delete(key)
        else:
            self._mem_fallback.pop(key, None)
