# Autonomous Incident & Knowledge Copilot

An enterprise-grade **Agentic AI + Production RAG + Microservices** platform for autonomous technical incident investigation, root cause analysis, MCP tool orchestration, and human-in-the-loop (HITL) remediation.

## Architecture Highlights
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts, SSE Live Investigation Workspace.
- **API Gateway**: FastAPI, JWT + Argon2id, RBAC (`Admin`, `Incident Manager`, `Support Engineer`, `Viewer`), Redis rate limiting, Correlation IDs.
- **Ingestion Pipeline**: RabbitMQ + DLQ, PDF/DOCX/TXT/MD/JSON/CSV parsing, semantic chunking, `pgvector` embeddings + BM25 FTS.
- **Production RAG**: Hybrid search (Dense + BM25 + Reciprocal Rank Fusion) + CPU-compatible Cross-Encoder reranking + RAG evaluation metrics.
- **Agent Orchestrator**: 14-node LangGraph conditional state graph with durable PostgreSQL checkpoints and HITL approval interrupts.
- **MCP Tool Gateway**: Server-side permission & approval enforcement over 3 Python MCP servers (`ticketing`, `log-lookup`, `database-reader`).
- **Multi-LLM & Memory**: Gemini primary + OpenAI/Anthropic fallback + Mock LLM mode, Redis Working Memory & Semantic Cache, PostgreSQL Episodic & Semantic Memory.

## Documentation
- [Project Overview](docs/PROJECT_OVERVIEW.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [API Specification](docs/API_SPECIFICATION.md)
- [Agent Workflow](docs/AGENT_WORKFLOW.md)
- [Security Design](docs/SECURITY_DESIGN.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)

## Quick Start (Local Docker Compose)
```bash
cp .env.example .env
docker compose up --build
```
Access the dashboard at `http://localhost:3000` and API docs at `http://localhost:8000/docs`.
