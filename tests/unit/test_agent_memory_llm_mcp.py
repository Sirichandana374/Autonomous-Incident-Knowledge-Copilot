"""Unit tests for Working Memory, Semantic Cache, Multi-LLM Router, and Agent State."""

import sys
from pathlib import Path
from uuid import uuid4

from shared.llm.router import MultiLlmRouter
from shared.llm.semantic_cache import SemanticCache
from shared.memory.working_memory import WorkingMemory


def test_working_memory_roundtrip_and_isolation():
    wm = WorkingMemory(ttl_seconds=60)
    org_a = str(uuid4())
    org_b = str(uuid4())
    run_id = str(uuid4())

    wm.save_context(org_a, run_id, {"step": "rca", "severity": "critical"})
    assert wm.load_context(org_a, run_id)["step"] == "rca"
    assert wm.load_context(org_b, run_id) == {}

    wm.clear_context(org_a, run_id)
    assert wm.load_context(org_a, run_id) == {}


def test_semantic_cache_hit_and_tenant_isolation():
    cache = SemanticCache()
    org_a = str(uuid4())
    org_b = str(uuid4())

    assert cache.lookup(org_a, "API login returning HTTP 500") is None
    cache.store(org_a, "API login returning HTTP 500", "Check Redis session store.")

    assert cache.lookup(org_a, "API login returning HTTP 500") == "Check Redis session store."
    assert cache.lookup(org_b, "API login returning HTTP 500") is None

    cache.invalidate(org_a)
    assert cache.lookup(org_a, "API login returning HTTP 500") is None


def test_multi_llm_router_mock_mode():
    router = MultiLlmRouter()
    resp = router.generate(prompt="Analyze HTTP 500 on /login", use_cache=False)
    assert resp.provider == "mock"
    assert "Evidence-based analysis" in resp.content


def test_agent_graph_compiles():
    orch_dir = str(Path(__file__).resolve().parents[2] / "services" / "agent-orchestrator")
    if orch_dir not in sys.path:
        sys.path.insert(0, orch_dir)

    from app.graph import build_investigation_graph

    compiled = build_investigation_graph()
    assert compiled is not None
