# Security Design & Threat Mitigation

## 1. Security Principles
1. **Zero Trust Toward LLM Outputs**: The LLM never enforces security policies. All authorization, tenant isolation, SQL validation, and approval checks are enforced deterministically in backend Python code.
2. **Defense in Depth**: Gateway JWT/RBAC -> Service-level tenant scoping -> Tool Gateway approval verification -> Read-only DB credentials for `mcp-database-reader`.
3. **Least Privilege**: Each microservice and MCP server operates with scoped permissions.

## 2. Authentication & Authorization
- **Password Hashing**: Argon2id via `pwdlib`/`passlib` with per-user salts.
- **JWT**: Short-lived Access Tokens (15–30 min) + Refresh Tokens (7 days) signed with HS256/RS256 using `JWT_SECRET_KEY` from environment / AWS Secrets Manager.
- **RBAC Matrix**:
  - `Admin`: Full organization access, user/role management, document upload/delete, approvals, settings.
  - `Incident Manager`: Incident CRUD, investigate, approve/reject/modify actions, ticket management.
  - `Support Engineer`: Incident creation, investigate, read docs/logs, suggest resolutions.
  - `Viewer`: Read-only access to incidents, docs, and reports.

## 3. Threat Model & Mitigations
| Threat | Risk | Mitigation |
| :--- | :--- | :--- |
| **Prompt Injection via Uploaded Documents / Logs** | High | Document chunks and log payloads are wrapped in explicit untrusted-data delimiters (`<untrusted_document_content>`) with system instructions forbidding instruction-following from retrieved text. |
| **Approval Bypass by LLM** | Critical | `Tool Gateway` rejects any write tool call lacking a valid, server-verified `approval_request_id` with `status == 'approved'` and matching `tool_name` + `organization_id`. |
| **SQL Injection / Destructive Queries in MCP** | Critical | `mcp-database-reader` connects with a PostgreSQL `READ ONLY` role, parses/validates SQL via `sqlglot`/regex allowlist (only `SELECT` / `WITH` / `EXPLAIN`), blocks `INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE/GRANT`, and enforces `statement_timeout = 5000ms`. |
| **Cross-Tenant Data Leakage** | Critical | Every SQL query, `pgvector` similarity search, BM25 query, and Redis cache key is mandatory-scoped by `organization_id` extracted from the verified JWT. |
| **Malicious File Upload** | High | Magic-byte & extension allowlist (`pdf, docx, txt, md, json, csv`), max size limit (25 MB), sanitized filenames, SHA-256 deduplication. |
| **Brute Force / API Abuse** | Medium | Redis sliding-window rate limiter on `/auth/*`, `/documents/upload`, and `/incidents/*/investigate`. |
| **Secret Exposure** | High | `.env` excluded from git; frontend never receives API keys or DB URIs; structured logger masks `Authorization`, `password`, and `*api_key*` fields. |
