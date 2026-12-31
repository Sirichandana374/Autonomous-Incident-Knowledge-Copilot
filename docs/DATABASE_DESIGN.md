# Database Design

## 1. Overview
PostgreSQL 16 with the `pgvector` extension serves as the unified relational, vector (semantic memory), episodic memory, and LangGraph checkpoint store. Every tenant-owned table includes an `organization_id` foreign key to enforce strict multi-tenant isolation.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    organizations ||--o{ users : contains
    organizations ||--o{ documents : owns
    organizations ||--o{ incidents : owns
    organizations ||--o{ historical_incidents : owns
    organizations ||--o{ audit_logs : records

    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : defines

    documents ||--o{ document_chunks : splits_into
    incidents ||--o{ incident_events : logs
    incidents ||--o{ agent_runs : triggers
    incidents ||--o{ incident_reports : produces

    agent_runs ||--o{ agent_checkpoints : persists
    agent_runs ||--o{ tool_executions : invokes
    agent_runs ||--o{ approval_requests : pauses_for
    agent_runs ||--o{ llm_usage : consumes

    approval_requests ||--o{ approval_decisions : receives
```

## 3. Core Tables & Schema Definitions

### Identity & RBAC
- **`organizations`**: `id (UUID PK)`, `name`, `slug (unique)`, `is_active`, `created_at`, `updated_at`
- **`users`**: `id (UUID PK)`, `organization_id (FK)`, `email (unique)`, `full_name`, `password_hash`, `is_active`, `is_deleted`, `created_at`, `updated_at`
- **`roles`**: `id (UUID PK)`, `name (Admin | Incident Manager | Support Engineer | Viewer)`, `description`
- **`permissions`**: `id (UUID PK)`, `code (e.g. incident:write, approval:decide, doc:upload)`, `description`
- **`user_roles`**: `user_id (FK)`, `role_id (FK)` (Composite PK)
- **`role_permissions`**: `role_id (FK)`, `permission_id (FK)` (Composite PK)

### Semantic Memory (Knowledge Base)
- **`documents`**: `id (UUID PK)`, `organization_id (FK)`, `uploaded_by (FK)`, `filename`, `content_type`, `file_size_bytes`, `sha256_hash`, `storage_path`, `version (int)`, `status (pending|processing|indexed|failed)`, `error_message`, `doc_type (runbook|api_doc|postmortem|guide)`, `metadata_json (JSONB)`, `chunk_count`, `is_deleted`, `indexed_at`, `created_at`, `updated_at`
- **`document_chunks`**: `id (UUID PK)`, `document_id (FK)`, `organization_id (FK)`, `chunk_index (int)`, `page_number (int)`, `content (TEXT)`, `tsv (TSVECTOR for BM25/FTS)`, `embedding (VECTOR(384))`, `metadata_json (JSONB)`, `created_at`
  - Indexes: `HNSW` index on `embedding` (`vector_cosine_ops`), `GIN` index on `tsv`, composite index on `(organization_id, document_id)`.

### Incident Management & Episodic Memory
- **`incidents`**: `id (UUID PK)`, `organization_id (FK)`, `created_by (FK)`, `assigned_to (FK nullable)`, `title`, `description`, `severity (critical|high|medium|low)`, `status (open|investigating|awaiting_approval|resolved|closed)`, `category`, `external_ticket_id`, `resolved_at`, `is_deleted`, `created_at`, `updated_at`
- **`incident_events`**: `id (UUID PK)`, `incident_id (FK)`, `organization_id (FK)`, `event_type`, `actor_type (user|agent|system)`, `actor_id`, `payload (JSONB)`, `created_at`
- **`incident_reports`**: `id (UUID PK)`, `incident_id (FK)`, `organization_id (FK)`, `agent_run_id (FK)`, `root_cause`, `resolution_summary`, `evidence_citations (JSONB)`, `confidence_score (FLOAT)`, `report_markdown (TEXT)`, `created_at`
- **`historical_incidents`**: `id (UUID PK)`, `organization_id (FK)`, `source_incident_id (FK nullable)`, `title`, `symptoms`, `root_cause`, `applied_resolution`, `severity`, `category`, `embedding (VECTOR(384))`, `metadata_json (JSONB)`, `resolved_at`, `created_at`

### Agent Orchestration, HITL & Tool Auditing
- **`agent_runs`**: `id (UUID PK)`, `incident_id (FK)`, `organization_id (FK)`, `status (running|paused_approval|completed|failed|cancelled)`, `current_node`, `iteration_count (int)`, `error_message`, `started_at`, `completed_at`
- **`agent_checkpoints`**: `id (UUID PK)`, `agent_run_id (FK)`, `thread_id (str)`, `checkpoint_id (str)`, `parent_checkpoint_id (str nullable)`, `node_name`, `state_json (JSONB)`, `created_at`
- **`tool_executions`**: `id (UUID PK)`, `agent_run_id (FK)`, `organization_id (FK)`, `mcp_server`, `tool_name`, `input_args (JSONB)`, `output_result (JSONB)`, `status (success|error|blocked|timeout)`, `duration_ms (int)`, `approval_request_id (FK nullable)`, `created_at`
- **`approval_requests`**: `id (UUID PK)`, `agent_run_id (FK)`, `incident_id (FK)`, `organization_id (FK)`, `requested_by_user_id (FK nullable)`, `tool_name`, `mcp_server`, `proposed_action`, `tool_args (JSONB)`, `reason`, `evidence (JSONB)`, `expected_impact`, `risk_level (low|medium|high|critical)`, `status (pending|approved|rejected|modification_requested|expired)`, `created_at`, `expires_at`
- **`approval_decisions`**: `id (UUID PK)`, `approval_request_id (FK)`, `decided_by (FK)`, `decision (approve|reject|request_modification)`, `comment`, `modified_args (JSONB nullable)`, `created_at`

### Observability & Governance
- **`llm_usage`**: `id (UUID PK)`, `organization_id (FK)`, `agent_run_id (FK nullable)`, `provider (gemini|openai|anthropic|mock)`, `model`, `prompt_tokens (int)`, `completion_tokens (int)`, `total_tokens (int)`, `estimated_cost_usd (NUMERIC(10,6))`, `latency_ms (int)`, `cache_hit (bool)`, `created_at`
- **`audit_logs`**: `id (UUID PK)`, `organization_id (FK)`, `user_id (FK nullable)`, `correlation_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `status`, `details (JSONB)`, `created_at`
