# Development Roadmap

## Phase Summary & Execution Plan

| Phase | Scope | Key Deliverables | Verification Gate |
| :--- | :--- | :--- | :--- |
| **1** | Architecture & Planning | 7 docs in `docs/`, `DEVELOPMENT_PROGRESS.md`, `BUG_TRACKER.md` | Docs complete & reviewed |
| **2** | Monorepo & Shared Core | Directory structure, `shared/` schemas, security, DB models, Alembic | Schema & package imports verified |
| **3** | API Gateway & Auth | FastAPI Gateway, JWT, Argon2, RBAC, Redis rate limit, Correlation IDs | Unit & Auth/RBAC pytest pass |
| **4** | Ingestion Microservice | RabbitMQ consumer, multi-format parser, chunking, embeddings, DLQ | Upload -> RabbitMQ -> pgvector test |
| **5** | Production RAG Pipeline | Dense + BM25 + RRF + CrossEncoder reranker + RAG eval metrics | Retrieval precision/recall & unit tests |
| **6** | LangGraph Agent | 14-node state graph, PostgreSQL checkpoints, HITL pause/resume | End-to-end mock & real agent tests |
| **7** | MCP Tool Gateway | `tool-gateway` + 3 MCP servers (Ticketing, Log Lookup, DB Reader) | MCP tool & SQL-guardrail tests |
| **8** | Memory Architecture | Redis Working Memory, PG Episodic Memory, pgvector Semantic Memory | Multi-tenant memory isolation tests |
| **9** | Multi-LLM & Cache | Gemini/OpenAI/Anthropic router, fallback, Mock LLM, Redis semantic cache | Fallback & cache hit/miss tests |
| **10** | Frontend SaaS App | React + TS + Tailwind + Shadcn-style UI, 8 pages, SSE live workspace | `tsc`, `eslint`, Vite build |
| **11** | Database & Seed Data | Alembic migrations + 10 runbooks, 5 API docs, 100 logs, 10 incidents | Seed script & migration up/down |
| **12** | Observability | OpenTelemetry traces, JSON logging, `/health`, `/ready`, `/metrics` | Trace & health endpoint checks |
| **13** | Security Hardening | Security test suite (SQLi, RBAC escalation, prompt injection, tenant leak) | All security tests pass |
| **14** | Docker & Local Stack | Multi-stage Dockerfiles, `docker-compose.yml`, Windows setup guide | `docker compose up --build` healthy |
| **15** | Automated Testing | Unit, Integration, Playwright E2E, Security, Locust Performance tests | Real test reports generated |
| **16** | CI/CD Pipeline | GitHub Actions (Ruff, Pytest, ESLint, Trivy, ECR/ECS OIDC deploy) | Workflow YAML validated |
| **17** | AWS Terraform | VPC, Subnets, ALB, ECS Fargate, RDS/PG, ElastiCache, S3, Secrets | `terraform validate` / readiness |
| **18–20** | Demo Data, Report & QA | `FINAL_PROJECT_REPORT.md` & `.pdf`, screenshots, 25-point checklist | All checklist items verified |
