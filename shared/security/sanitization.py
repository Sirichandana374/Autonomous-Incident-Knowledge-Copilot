"""Input sanitization, prompt-injection delimiters, and read-only SQL validation."""

import re

_FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|GRANT|REVOKE|COPY|EXEC|EXECUTE|CALL|MERGE)\b",
    re.IGNORECASE,
)
_ALLOWED_SQL_START = re.compile(r"^\s*(SELECT|WITH|EXPLAIN)\b", re.IGNORECASE)


def wrap_untrusted_content(source_name: str, content: str) -> str:
    """Wrap retrieved document or log text to mitigate prompt injection."""
    safe_source = re.sub(r"[^\w.\- ]", "_", source_name)[:120]
    return (
        f"<untrusted_document_content source=\"{safe_source}\">\n"
        f"{content}\n"
        f"</untrusted_document_content>"
    )


def sanitize_filename(filename: str) -> str:
    """Strip path traversal characters (both / and \\) from uploaded filenames."""
    normalized = filename.replace("\\", "/").strip()
    base = normalized.rsplit("/", 1)[-1]
    sanitized = re.sub(r"[^a-zA-Z0-9._\-]", "_", base).replace("..", "_")
    return sanitized or "uploaded_file"


def validate_read_only_sql(query: str) -> tuple[bool, str]:
    """Validate that a SQL query is strictly read-only and single-statement."""
    if not query or not query.strip():
        return False, "SQL query cannot be empty."

    cleaned = query.strip()
    # Reject multiple statements separated by semicolons
    without_trailing = cleaned.rstrip(";").strip()
    if ";" in without_trailing:
        return False, "Multiple SQL statements are not permitted."

    if not _ALLOWED_SQL_START.match(without_trailing):
        return False, "Only SELECT, WITH, or EXPLAIN queries are permitted."

    match = _FORBIDDEN_SQL_KEYWORDS.search(without_trailing)
    if match:
        return False, f"Forbidden SQL keyword detected: {match.group(1).upper()}"

    return True, "OK"
