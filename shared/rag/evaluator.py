"""RAG evaluation metrics: Recall@K, Precision@K, MRR, and faithfulness/relevance."""

import re


def recall_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    if not relevant_ids:
        return 0.0
    top_k = set(retrieved_ids[:k])
    return len(top_k & relevant_ids) / len(relevant_ids)


def precision_at_k(retrieved_ids: list[str], relevant_ids: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top_k = retrieved_ids[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant_ids)
    return hits / len(top_k)


def mean_reciprocal_rank(queries_results: list[tuple[list[str], set[str]]]) -> float:
    if not queries_results:
        return 0.0
    rr_sum = 0.0
    for retrieved, relevant in queries_results:
        for idx, item in enumerate(retrieved, start=1):
            if item in relevant:
                rr_sum += 1.0 / idx
                break
    return rr_sum / len(queries_results)


def evaluate_rag_response(
    query: str,
    answer: str,
    contexts: list[str],
) -> dict[str, float]:
    """Compute lightweight lexical faithfulness, answer relevance, and context relevance."""
    def tokenize(s):
        return set(re.findall(r"[a-z0-9_]{3,}", s.lower()))
    q_tokens = tokenize(query)
    a_tokens = tokenize(answer)
    c_tokens = set().union(*(tokenize(c) for c in contexts)) if contexts else set()

    faithfulness = len(a_tokens & c_tokens) / max(len(a_tokens), 1)
    answer_relevance = len(a_tokens & q_tokens) / max(len(q_tokens), 1)
    context_relevance = len(c_tokens & q_tokens) / max(len(q_tokens), 1)

    return {
        "faithfulness": round(faithfulness, 4),
        "answer_relevance": round(answer_relevance, 4),
        "context_relevance": round(context_relevance, 4),
    }
