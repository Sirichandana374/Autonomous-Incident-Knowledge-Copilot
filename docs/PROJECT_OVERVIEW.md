# Project Overview: Autonomous Incident & Knowledge Copilot

## 1. Executive Summary
The **Autonomous Incident & Knowledge Copilot** is an enterprise-grade, multi-tenant Agentic AI and Production Retrieval-Augmented Generation (RAG) platform designed to automate technical incident investigation, root cause analysis (RCA), and resolution orchestration. Unlike basic chatbots, the platform operates as a stateful, human-in-the-loop (HITL) engineering copilot that autonomously queries internal runbooks, correlates structured application logs, searches historical incident memory, and invokes external operational tools via the Model Context Protocol (MCP) — while strictly enforcing human approval before executing any state-mutating or sensitive write operations.

## 2. Problem Statement
Modern engineering and SRE teams face high Mean Time to Resolution (MTTR) during production incidents due to:
- **Fragmented Knowledge**: Runbooks, API specifications, and post-mortems are scattered across PDFs, Markdown files, and wikis.
- **Manual Correlation**: Engineers must manually cross-reference application logs, database metrics, and historical tickets under high pressure.
- **Alert Fatigue & Context Switching**: Switching between ticketing systems (Jira/ServiceNow), log aggregators, and databases slows down triage.
- **Governance & Safety Risks**: Unrestricted AI automation poses severe risks if an agent executes destructive commands or mutates production state without human oversight.

## 3. Proposed Solution
A microservices-based platform combining:
1. **Stateful LangGraph Agent Orchestrator**: A 14-node conditional state graph with PostgreSQL-backed durable checkpoints and HITL interrupts.
2. **Production Hybrid RAG Pipeline**: Semantic chunking, dense vector search (`pgvector`), BM25 keyword search, Reciprocal Rank Fusion (RRF), and CPU-compatible cross-encoder reranking.
3. **Three-Tier Memory Architecture**:
   - *Working Memory* (Redis): Ephemeral conversation, incident context, and tool results with TTL.
   - *Episodic Memory* (PostgreSQL): Historical incidents, root causes, and applied resolutions.
   - *Semantic Memory* (PostgreSQL + `pgvector`): Indexed runbooks, API docs, and troubleshooting guides.
4. **MCP Tool Gateway**: Standardized Model Context Protocol servers for Ticketing, Log Lookup, and Read-Only Database Inspection, with strict Pydantic schemas and server-side RBAC.
5. **Multi-LLM Router & Semantic Cache**: Gemini as primary LLM with optional OpenAI/Anthropic fallback, exponential backoff, token/cost tracking, and Redis semantic caching.
6. **Enterprise React Dashboard**: Real-time SSE/WebSocket investigation workspace, Human Approval Queue, Knowledge Base ingestion dashboard, and Agent Execution History.

## 4. Target Users & Roles (RBAC)
| Role | Capabilities |
| :--- | :--- |
| **Admin** | Manage users/roles, upload/delete documents, view all incidents, approve/reject sensitive actions, configure LLM & MCP integrations. |
| **Incident Manager** | Investigate incidents, approve/reject/modify sensitive actions, create and manage tickets, view all reports. |
| **Support Engineer** | Investigate incidents, retrieve documentation, search logs, suggest resolutions, trigger non-destructive read tools. |
| **Viewer** | Read-only access to incidents, investigation traces, and final reports. Cannot execute tools or approve actions. |

## 5. Success Criteria
- End-to-end incident investigation from intake to verified resolution report with full citation traceability.
- Zero unauthorized write executions; 100% of sensitive actions gated by durable HITL interrupts and server-side RBAC.
- Multi-tenant isolation across PostgreSQL queries, `pgvector` retrieval, and Redis semantic cache keys.
- Full observability via OpenTelemetry, structured JSON logs with correlation IDs, and health/metrics endpoints.
- Containerized one-command local startup (`docker compose up --build`) and production-ready AWS ECS Fargate Terraform configuration.
