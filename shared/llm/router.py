"""Unified Multi-LLM Router (Gemini Primary, OpenAI/Anthropic Optional, Mock Mode)."""

import logging
import random
import time
from dataclasses import dataclass
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from shared.database.models import LlmUsage
from shared.llm.semantic_cache import SemanticCache
from shared.utilities.config import get_settings

logger = logging.getLogger("llm-router")

# Approximate per-1K token pricing (USD) for cost estimation
_COST_PER_1K = {
    "gemini": 0.00015,
    "openai": 0.00030,
    "anthropic": 0.00300,
    "mock": 0.0,
}


@dataclass
class LlmResponse:
    content: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    cache_hit: bool = False


class MultiLlmRouter:
    """Routes LLM calls with fallback, exponential backoff + jitter, and semantic caching."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.cache = SemanticCache()

    def available_providers(self) -> list[str]:
        providers: list[str] = []
        primary = self.settings.primary_llm_provider.lower()
        configured = {
            "gemini": bool(self.settings.gemini_api_key),
            "openai": bool(self.settings.openai_api_key),
            "anthropic": bool(self.settings.anthropic_api_key),
        }
        if configured.get(primary):
            providers.append(primary)
        for name in ("gemini", "openai", "anthropic"):
            if name != primary and configured.get(name):
                providers.append(name)
        return providers

    def generate(
        self,
        prompt: str,
        system_prompt: str = "You are an enterprise SRE incident investigation copilot.",
        organization_id: UUID | None = None,
        agent_run_id: UUID | None = None,
        db: Session | None = None,
        use_cache: bool = True,
    ) -> LlmResponse:
        if use_cache and organization_id:
            cached = self.cache.lookup(organization_id, prompt)
            if cached is not None:
                resp = LlmResponse(
                    content=cached,
                    provider="semantic-cache",
                    model="redis-cache",
                    prompt_tokens=0,
                    completion_tokens=0,
                    latency_ms=1,
                    cache_hit=True,
                )
                self._record_usage(db, organization_id, agent_run_id, resp)
                return resp

        if self.settings.mock_llm_mode or not self.available_providers():
            resp = self._mock_generate(prompt)
            if use_cache and organization_id:
                self.cache.store(organization_id, prompt, resp.content)
            self._record_usage(db, organization_id, agent_run_id, resp)
            return resp

        last_err: Exception | None = None
        for provider in self.available_providers():
            for attempt in range(3):
                try:
                    resp = self._call_provider(provider, system_prompt, prompt)
                    if use_cache and organization_id:
                        self.cache.store(organization_id, prompt, resp.content)
                    self._record_usage(db, organization_id, agent_run_id, resp)
                    return resp
                except Exception as exc:
                    last_err = exc
                    backoff = (0.5 * (2**attempt)) + random.uniform(0, 0.25)
                    logger.warning("LLM provider %s attempt %d failed: %s", provider, attempt + 1, exc)
                    time.sleep(backoff)

        logger.error("All configured LLM providers failed (%s); falling back to safe summary", last_err)
        return self._mock_generate(prompt)

    def _call_provider(self, provider: str, system_prompt: str, prompt: str) -> LlmResponse:
        start = time.perf_counter()
        if provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.settings.gemini_model}:generateContent?key={self.settings.gemini_api_key}"
            )
            payload = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": prompt}]}],
            }
            with httpx.Client(timeout=20.0) as client:
                r = client.post(url, json=payload)
                r.raise_for_status()
                data = r.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            return LlmResponse(
                content=text,
                provider="gemini",
                model=self.settings.gemini_model,
                prompt_tokens=int(usage.get("promptTokenCount", len(prompt) // 4)),
                completion_tokens=int(usage.get("candidatesTokenCount", len(text) // 4)),
                latency_ms=int((time.perf_counter() - start) * 1000),
            )

        if provider == "openai":
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
                    json={
                        "model": self.settings.openai_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt},
                        ],
                    },
                )
                r.raise_for_status()
                data = r.json()
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return LlmResponse(
                content=text,
                provider="openai",
                model=self.settings.openai_model,
                prompt_tokens=int(usage.get("prompt_tokens", 0)),
                completion_tokens=int(usage.get("completion_tokens", 0)),
                latency_ms=int((time.perf_counter() - start) * 1000),
            )

        if provider == "anthropic":
            with httpx.Client(timeout=20.0) as client:
                r = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": self.settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": self.settings.anthropic_model,
                        "max_tokens": 1024,
                        "system": system_prompt,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                r.raise_for_status()
                data = r.json()
            text = data["content"][0]["text"]
            usage = data.get("usage", {})
            return LlmResponse(
                content=text,
                provider="anthropic",
                model=self.settings.anthropic_model,
                prompt_tokens=int(usage.get("input_tokens", 0)),
                completion_tokens=int(usage.get("output_tokens", 0)),
                latency_ms=int((time.perf_counter() - start) * 1000),
            )

        raise ValueError(f"Unsupported provider: {provider}")

    def _mock_generate(self, prompt: str) -> LlmResponse:
        summary = (
            "Evidence-based analysis (Mock LLM Mode): Correlated retrieved runbooks, "
            "structured error logs, and historical incident records. Recommended action "
            "is grounded in cited evidence; human approval is required for write operations."
        )
        return LlmResponse(
            content=summary,
            provider="mock",
            model="mock-copilot-v1",
            prompt_tokens=max(len(prompt) // 4, 1),
            completion_tokens=len(summary) // 4,
            latency_ms=5,
        )

    @staticmethod
    def _record_usage(
        db: Session | None,
        organization_id: UUID | None,
        agent_run_id: UUID | None,
        resp: LlmResponse,
    ) -> None:
        if db is None or organization_id is None:
            return
        total = resp.prompt_tokens + resp.completion_tokens
        rate = _COST_PER_1K.get(resp.provider, 0.0)
        cost = round((total / 1000.0) * rate, 6)
        db.add(
            LlmUsage(
                organization_id=organization_id,
                agent_run_id=agent_run_id,
                provider=resp.provider,
                model=resp.model,
                prompt_tokens=resp.prompt_tokens,
                completion_tokens=resp.completion_tokens,
                total_tokens=total,
                estimated_cost_usd=cost,
                latency_ms=resp.latency_ms,
                cache_hit=resp.cache_hit,
            )
        )
        db.commit()
