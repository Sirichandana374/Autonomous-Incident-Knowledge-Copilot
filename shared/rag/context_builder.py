"""Evidence-grounded LLM context construction with prompt-injection delimiters."""

from shared.rag.hybrid_retriever import CandidateChunk
from shared.security.sanitization import wrap_untrusted_content


def build_rag_context(
    chunks: list[CandidateChunk],
    historical_incidents: list[dict] | None = None,
) -> tuple[str, list[dict]]:
    """Build formatted LLM context and structured citation metadata."""
    sections: list[str] = []
    citations: list[dict] = []

    if chunks:
        sections.append("### Retrieved Knowledge Base Evidence")
        for idx, chunk in enumerate(chunks, start=1):
            page_str = f"p.{chunk.page_number}" if chunk.page_number else "n/a"
            wrapped = wrap_untrusted_content(f"{chunk.filename} ({page_str})", chunk.content)
            sections.append(
                f"[{idx}] Source: {chunk.filename} | Page: {page_str} | "
                f"RerankScore: {chunk.rerank_score:.4f}\n{wrapped}"
            )
            citations.append(
                {
                    "index": idx,
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "filename": chunk.filename,
                    "page_number": chunk.page_number,
                    "score": round(chunk.rerank_score, 4),
                }
            )
    else:
        sections.append("### Retrieved Knowledge Base Evidence\nNo matching documentation found.")

    if historical_incidents:
        sections.append("\n### Similar Historical Incidents (Episodic Memory)")
        for idx, hist in enumerate(historical_incidents, start=1):
            sections.append(
                f"[H{idx}] {hist.get('title', 'Untitled')} (Severity: {hist.get('severity', 'unknown')})\n"
                f"Root Cause: {hist.get('root_cause', 'N/A')}\n"
                f"Applied Resolution: {hist.get('applied_resolution', 'N/A')}"
            )

    return "\n\n".join(sections), citations
