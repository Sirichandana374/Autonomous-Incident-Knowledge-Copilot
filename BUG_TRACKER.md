# Bug Tracker

Track all discovered issues, root causes, fixes, and verification statuses across phases.

| ID | Phase | Component | Description | Status | Resolution |
| :--- | :--- | :--- | :--- | :--- | :--- |
| BUG-001 | Phase 1 | Host Environment | `python`, `node`, `npm`, `docker`, and `git` are not installed or not on `PATH` on this Windows machine (`winget.exe` is available). | Resolved | Installed Python 3.15.3, Node.js v26.15.1, Docker 29.10.2, and Git 2.56.1. |
| BUG-002 | Phase 15 | Frontend (`package.json`) | `postcss@^10.4.49` does not exist on npm registry. | Fixed | Updated `postcss` to `^8.4.49` in `frontend/package.json`. |
| BUG-003 | Phase 15 | Python Tests & Telemetry | `shared/utilities/telemetry.py` missed `Any` import, and `sys.modules["app"]` collided across microservice tests. | Fixed | Added `Any` import in `telemetry.py` and isolated `app` module loading in `tests/`. |
| BUG-004 | Phase 15 | Frontend (`vite-env.d.ts`) | `tsc -b` failed with `Property 'env' does not exist on type 'ImportMeta'`. | Fixed | Added `frontend/src/vite-env.d.ts` with `/// <reference types="vite/client" />`. |
| BUG-005 | Phase 14 | `Dockerfile.python` | `-r ../../shared/requirements.txt` failed because `service_requirements.txt` was copied to `/build/` instead of `/build/${SERVICE_DIR}/`. | Fixed | Preserved `${SERVICE_DIR}` path in `/build/${SERVICE_DIR}/requirements.txt`. |
| BUG-006 | Phase 14 | `ingestion-service` & `agent-orchestrator` | `sentence-transformers` pulled multi-GB NVIDIA CUDA PyTorch wheels in Docker build. | Fixed | Pinned `torch==2.5.1+cpu` with `--extra-index-url https://download.pytorch.org/whl/cpu` for fast CPU-only builds. |
| BUG-007 | Phase 14 | MCP Servers & `tool-gateway` | `mcp==1.2.1` uses `sse` transport (`mcp.client.sse`), not `streamable-http`. | Fixed | Switched MCP servers and `tool-gateway` to `sse` transport and `/sse` URLs. |
| BUG-008 | Phase 14 | `alembic.ini` | `alembic upgrade head` failed with `KeyError: 'qualname'` in `logging.config.fileConfig`. | Fixed | Added `qualname` entries to `[logger_sqlalchemy]` and `[logger_alembic]`. |
| BUG-009 | Phase 15 | `scripts/seed_data.py` | Pydantic `EmailStr` rejected `@acme-sre.local` with HTTP 422 on `/api/v1/auth/login`. | Fixed | Updated seeded user emails to `@acme-sre.com`. |
| BUG-010 | Phase 15 | `RABBITMQ_URL` | Trailing `//` in `RABBITMQ_URL` caused `pika` vhost error `(530) NOT_ALLOWED - vhost not found`. | Fixed | Changed trailing `//` to `/` in `docker-compose.yml`, `.env.example`, and `config.py`. |
| BUG-011 | Phase 15 | `api-gateway` (`documents.py`) | `15s` timeout on `/api/v1/documents/search` was too short during first-time Cross-Encoder model download. | Fixed | Increased timeout to `60s`. |
| BUG-012 | Phase 15 | `agent-orchestrator` (`nodes.py`, `state.py`) | Parallel LangGraph fan-out nodes returned full `state`, triggering `INVALID_CONCURRENT_GRAPH_UPDATE` on `run_id`. | Fixed | Made parallel nodes return only their own updated keys and used `Annotated[list[str], operator.add]` for `errors`. |
| BUG-013 | Phase 16 | `shared/security/sanitization.py` | `os.path.basename` on Linux did not strip Windows `..\\` path traversal. | Fixed | Normalized `\\` to `/` before extracting basename and replaced `..` with `_`. |
