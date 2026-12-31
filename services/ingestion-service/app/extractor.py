"""Multi-format document text extraction preserving page numbers and metadata."""

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ExtractedSegment:
    """A logical text segment (e.g. a PDF page or document section)."""

    text: str
    page_number: int | None = None
    metadata: dict | None = None


def clean_text(raw: str) -> str:
    """Normalize whitespace and strip null bytes from extracted text."""
    cleaned = raw.replace("\x00", " ")
    lines = [" ".join(line.split()) for line in cleaned.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def extract_segments(file_path: str) -> list[ExtractedSegment]:
    """Extract cleaned text segments from PDF, DOCX, TXT, MD, JSON, or CSV files."""
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        reader = PdfReader(str(path))
        segments: list[ExtractedSegment] = []
        for idx, page in enumerate(reader.pages, start=1):
            txt = clean_text(page.extract_text() or "")
            if txt:
                segments.append(ExtractedSegment(text=txt, page_number=idx))
        return segments

    if ext == ".docx":
        doc = DocxDocument(str(path))
        paragraphs = [clean_text(p.text) for p in doc.paragraphs if clean_text(p.text)]
        joined = "\n\n".join(paragraphs)
        return [ExtractedSegment(text=joined, page_number=1)] if joined else []

    raw_text = path.read_text(encoding="utf-8", errors="replace")

    if ext == ".json":
        try:
            parsed = json.loads(raw_text)
            formatted = json.dumps(parsed, indent=2)
            return [ExtractedSegment(text=formatted, page_number=1, metadata={"format": "json"})]
        except json.JSONDecodeError:
            return [ExtractedSegment(text=clean_text(raw_text), page_number=1)]

    if ext == ".csv":
        reader = csv.reader(io.StringIO(raw_text))
        rows = [", ".join(row) for row in reader if any(cell.strip() for cell in row)]
        joined = "\n".join(rows)
        return [ExtractedSegment(text=joined, page_number=1, metadata={"format": "csv"})] if joined else []

    # .txt, .md, and fallback
    cleaned = clean_text(raw_text)
    return [ExtractedSegment(text=cleaned, page_number=1)] if cleaned else []
