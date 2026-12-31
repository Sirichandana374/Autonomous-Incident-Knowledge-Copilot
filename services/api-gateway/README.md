# API Gateway Service

FastAPI-based enterprise API Gateway (Port `8000`) providing:
- User registration, login, and JWT access/refresh tokens (`Argon2id` hashing)
- Role-Based Access Control (`Admin`, `Incident Manager`, `Support Engineer`, `Viewer`)
- Redis-backed sliding-window rate limiting (with in-memory fallback)
- `X-Correlation-ID` distributed tracing & structured JSON logging
- Document upload validation, deduplication, and RabbitMQ event publishing
- Incident management, SSE investigation stream proxy, and HITL approval decisions

## Local Run
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
OpenAPI docs available at `http://localhost:8000/docs`.
