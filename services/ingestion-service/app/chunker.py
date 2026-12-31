"""Semantic boundary-aware text chunker with overlap and page metadata."""

import re
from dataclasses import dataclass

from app.extractor import ExtractedSegment

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n{2,}")


@dataclass
class TextChunk:
    chunk_index: int
    page_number: int | None
    content: str
    metadata: dict


def semantic_chunk_segments(
    segments: list[ExtractedSegment],
    max_chars: int = 800,
    overlap_chars: int = 120,
) -> list[TextChunk]:
    """Split extracted segments into overlapping semantic chunks preserving page numbers."""
    chunks: list[TextChunk] = []
    chunk_idx = 0

    for seg in segments:
        sentences = [s.strip() for s in _SENTENCE_SPLIT.split(seg.text) if s.strip()]
        if not sentences:
            continue

        current_parts: list[str] = []
        current_len = 0

        for sentence in sentences:
            if current_len + len(sentence) + 1 > max_chars and current_parts:
                chunk_text = " ".join(current_parts).strip()
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_number=seg.page_number,
                        content=chunk_text,
                        metadata=dict(seg.metadata or {}),
                    )
                )
                chunk_idx += 1

                # Keep trailing overlap
                overlap_parts: list[str] = []
                overlap_len = 0
                for part in reversed(current_parts):
                    if overlap_len + len(part) + 1 <= overlap_chars:
                        overlap_parts.insert(0, part)
                        overlap_len += len(part) + 1
                    else:
                        break
                current_parts = overlap_parts
                current_len = overlap_len

            current_parts.append(sentence)
            current_len += len(sentence) + 1

        if current_parts:
            chunk_text = " ".join(current_parts).strip()
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    page_number=seg.page_number,
                    content=chunk_text,
                    metadata=dict(seg.metadata or {}),
                )
            )
            chunk_idx += 1

    return chunks
