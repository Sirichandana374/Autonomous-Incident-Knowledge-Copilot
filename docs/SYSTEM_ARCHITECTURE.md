# System Architecture

## 1. High-Level Microservices Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend (React + TypeScript + Vite)"]
        UI["Enterprise SaaS Dashboard"]
        SSE["SSE / WebSocket Client"]
    end

    subgraph Edge["Edge & Gateway"]
        NGINX["Nginx Reverse Proxy"]
        GW["API Gateway (FastAPI)\nJWT, RBAC, Rate Limit, Correlation ID"]
    end

    subgraph CoreServices["Core Microservices"]
        ING["Ingestion Service\nDocling/PyPDF, Chunking, Embeddings, BM25"]
        AGENT["Agent Orchestrator (LangGraph)\n14-Node State Graph, HITL Checkpoints"]
        TOOLGW["Tool Gateway\nPermission Check, Approval Gate, Audit Log"]
        TICKET["Ticket Service\nInternal/Mock Jira & ServiceNow"]
        LOGSVC["Log Service\nStructured Log Store & Trace Query"]
    end

    subgraph MCP["MCP Servers (Python MCP SDK)"]
        MCP_T["Ticketing MCP Server"]
        MCP_L["Log Lookup MCP Server"]
        MCP_D["Database Reader MCP Server (Read-Only)"]
    end

    subgraph Data["Data & Messaging"]
        PG[("PostgreSQL + pgvector\nRelational + Semantic + Checkpoints")]
        REDIS[("Redis\nWorking Memory, Rate Limit, Semantic Cache")]
        RMQ[["RabbitMQ\nAsync Document Ingestion + DLQ"]]
        S3[("Local Storage / AWS S3\nRaw Uploaded Documents")]
    end

    subgraph AI["AI & Observability"]
        LLM["Multi-LLM Router\nGemini (Primary), OpenAI, Anthropic"]
        OTEL["OpenTelemetry / Arize Phoenix / LangSmith"]
    end

    UI --> NGINX --> GW
    SSE <--> GW
    GW <--> REDIS
    GW --> PG
    GW --> RMQ
    GW --> S3
    GW <--> AGENT
    GW <--> TOOLGW

    RMQ --> ING
    ING --> S3
    ING --> PG

    AGENT <--> PG
    AGENT <--> REDIS
    AGENT <--> LLM
    AGENT <--> TOOLGW

    TOOLGW --> MCP_T --> TICKET
    TOOLGW --> MCP_L --> LOGSVC
    TOOLGW --> MCP_D --> PG

    CoreServices -.-> OTEL
    GW -.-> OTEL
```

## 2. Service Responsibilities & Boundaries

| Service | Port (Local) | Responsibilities | Storage / Dependencies |
| :--- | :--- | :--- | :--- |
| **frontend** | `3000` (dev `5173`) | React SPA, TanStack Query, Recharts, SSE live investigation view, Approval UI | API Gateway |
| **api-gateway** | `8000` | Auth (JWT/Argon2), RBAC, Rate Limiting, File Upload, Incident/Approval APIs, SSE Proxy | PostgreSQL, Redis, RabbitMQ, S3/Local |
| **ingestion-service** | `8001` | Async RabbitMQ consumer, text extraction, semantic chunking, embedding, BM25 indexing, DLQ retries | RabbitMQ, PostgreSQL (`pgvector`), S3/Local |
| **agent-orchestrator** | `8002` | LangGraph 14-node stateful workflow, Hybrid RAG + Reranking, Multi-LLM Router, Semantic Cache, HITL Checkpoints | PostgreSQL, Redis, Tool Gateway, LLM APIs |
| **tool-gateway** | `8003` | Server-side tool authorization, approval verification, rate limiting, audit logging, MCP client routing | PostgreSQL, MCP Servers |
| **ticket-service** | `8004` | Mocked enterprise ticketing backend (CRUD, assignment, comments, status) | PostgreSQL |
| **log-service** | `8005` | Structured log storage, error aggregation, service health, distributed trace lookup | PostgreSQL |
| **mcp-ticketing** | `8011` | MCP server exposing `create_ticket`, `get_ticket`, `update_ticket`, `assign_ticket`, `add_ticket_comment`, `get_ticket_status` | Ticket Service |
| **mcp-log-lookup** | `8012` | MCP server exposing `search_logs`, `get_error_details`, `get_service_health`, `retrieve_recent_errors`, `get_trace_details` | Log Service |
| **mcp-database-reader** | `8013` | MCP server exposing `get_database_schema`, `execute_read_only_query`, `get_table_statistics`, `inspect_database_health` | PostgreSQL (Read-Only role) |

## 3. Complete Request Lifecycle (Incident Investigation)

```mermaid
sequenceDiagram
    actor User as Support Engineer
    participant FE as Frontend
    participant GW as API Gateway
    participant AG as Agent Orchestrator
    participant RAG as Hybrid RAG + Reranker
    participant TG as Tool Gateway
    participant MCP as MCP Servers
    actor Mgr as Incident Manager

    User->>FE: Submit Incident ("API returning HTTP 500")
    FE->>GW: POST /api/v1/incidents (JWT)
    GW->>GW: Validate JWT, RBAC, Correlation-ID
    GW->>AG: POST /internal/investigations/start
    AG-->>FE: SSE Stream (Node progress updates)

    AG->>AG: Intake -> Classify -> Severity -> Query Understanding
    par Parallel Investigation
        AG->>RAG: Hybrid Search (pgvector + BM25 + RRF + CrossEncoder)
        AG->>TG: Read-only MCP (search_logs, retrieve_recent_errors)
        TG->>MCP: Invoke mcp-log-lookup
        AG->>AG: Search Episodic Memory (historical_incidents)
    end
    AG->>AG: Root Cause Analysis -> Resolution Recommendation
    AG->>AG: Tool Selection -> Sensitive Write Needed (e.g. restart/update ticket)
    AG->>GW: Persist Checkpoint & Create ApprovalRequest
    AG-->>FE: SSE Event: APPROVAL_REQUIRED (Paused)

    Mgr->>FE: Review Evidence, Risk, Impact
    Mgr->>GW: POST /api/v1/approvals/{id}/decision (APPROVE)
    GW->>GW: Verify Role (Admin/Incident Manager) & Log Decision
    GW->>AG: POST /internal/investigations/{run_id}/resume
    AG->>TG: Execute Approved Tool (with approval_id)
    TG->>TG: Validate ApprovalToken + RBAC + AuditLog
    TG->>MCP: Execute Write Tool
    AG->>AG: Verification -> Final Report Generation
    AG-->>FE: SSE Event: INVESTIGATION_COMPLETED
```

## 4. Communication Mechanisms
- **Synchronous REST (HTTP/JSON)**: Client-to-Gateway and internal service-to-service control calls with `X-Correlation-ID` propagation.
- **Server-Sent Events (SSE)**: Real-time streaming of LangGraph node transitions, retrieved citations, tool calls, and HITL pause notifications to the UI.
- **Asynchronous Messaging (RabbitMQ)**: Decoupled document ingestion pipeline with `document.uploaded` exchange, retry queues, and `document.dlq` dead-letter queue.
- **Model Context Protocol (MCP)**: Streamable HTTP / SSE transport between `tool-gateway` and the three independent Python MCP servers.
