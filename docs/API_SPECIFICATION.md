# API Specification (v1)

All public endpoints are served through the **API Gateway** under `/api/v1` with `Authorization: Bearer <access_token>` (except `/auth/*`, `/health`, `/ready`, `/metrics`). Every response includes `X-Correlation-ID`.

## 1. Authentication & Users
| Method | Endpoint | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register a new user & organization (default Viewer or configured role) |
| `POST` | `/api/v1/auth/login` | Public | Authenticate with email/password; returns access + refresh JWT |
| `POST` | `/api/v1/auth/refresh` | Public | Exchange valid refresh token for new access token |
| `POST` | `/api/v1/auth/forgot-password` | Public | Request password reset token (logged/mocked email in dev) |
| `GET` | `/api/v1/auth/me` | Any Auth | Return current user profile, organization, and permissions |
| `GET` | `/api/v1/users` | Admin | List organization users |
| `PATCH` | `/api/v1/users/{user_id}/role` | Admin | Assign or update user role |

## 2. Knowledge Base & Document Ingestion
| Method | Endpoint | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/documents/upload` | Admin, Incident Manager | Upload PDF/DOCX/TXT/MD/JSON/CSV; validates size/type/hash, stores file, publishes RabbitMQ event |
| `GET` | `/api/v1/documents` | Any Auth | List documents with status, version, metadata filters |
| `GET` | `/api/v1/documents/stats` | Any Auth | Ingestion dashboard stats (total, processing, indexed, failed, last_ingestion_at) |
| `GET` | `/api/v1/documents/{doc_id}` | Any Auth | Get document metadata and chunk count |
| `DELETE` | `/api/v1/documents/{doc_id}` | Admin | Soft-delete document and remove chunks from index |
| `POST` | `/api/v1/documents/search` | Any Auth | Run Hybrid RAG search (dense + BM25 + RRF + CrossEncoder rerank) |

## 3. Incidents & AI Investigation
| Method | Endpoint | Roles | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/incidents` | Admin, Incident Manager, Support Engineer | Create a new incident |
| `GET` | `/api/v1/incidents` | Any Auth | List/filter/sort incidents (severity, status, search query) |
| `GET` | `/api/v1/incidents/{id}` | Any Auth | Get incident details, timeline events, and latest report |
| `PATCH` | `/api/v1/incidents/{id}` | Admin, Incident Manager | Update incident status, severity, or assignee |
| `POST` | `/api/v1/incidents/{id}/investigate` | Admin, Incident Manager, Support Engineer | Start autonomous LangGraph investigation |
| `GET` | `/api/v1/incidents/{id}/stream` | Any Auth | SSE stream of live agent node updates, evidence, and approval prompts |
| `GET` | `/api/v1/incidents/{id}/report` | Any Auth | Retrieve generated incident investigation report |

## 4. Human-in-the-Loop Approvals
| Method | Endpoint | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/approvals` | Any Auth | List approval requests (filter by `status=pending`) |
| `GET` | `/api/v1/approvals/{id}` | Any Auth | Get full approval request context, evidence, and risk level |
| `POST` | `/api/v1/approvals/{id}/decision` | Admin, Incident Manager | Submit `approve`, `reject`, or `request_modification` and resume agent checkpoint |

## 5. Agent Execution History, Dashboard & Settings
| Method | Endpoint | Roles | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/agent-runs` | Any Auth | List agent runs with status, duration, token usage, tool count |
| `GET` | `/api/v1/agent-runs/{run_id}` | Any Auth | Detailed execution trace, tool calls, and checkpoints |
| `GET` | `/api/v1/dashboard/metrics` | Any Auth | Aggregated KPIs (open, resolved, critical, MTTR, agent success rate, doc count) |
| `GET` | `/api/v1/settings/llm-providers` | Admin | View configured LLM providers and health status (no secrets returned) |
| `GET` | `/api/v1/audit-logs` | Admin | View security & tool execution audit trail |

## 6. Operational Endpoints (Every Service)
- `GET /health` — Liveness probe (`{"status": "ok", "service": "..."}`)
- `GET /ready` — Readiness probe verifying DB, Redis, and RabbitMQ connectivity
- `GET /metrics` — Prometheus / OpenTelemetry metrics endpoint
