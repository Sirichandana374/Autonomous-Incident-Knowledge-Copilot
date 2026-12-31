"""FastAPI API Gateway application entrypoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.middleware import (
    CorrelationIdMiddleware,
    RateLimitMiddleware,
    register_exception_handlers,
)
from app.routes import approvals, auth, dashboard, documents, health, incidents
from shared.utilities.config import get_settings
from shared.utilities.logging import configure_logging
from shared.utilities.telemetry import init_telemetry

settings = get_settings()
configure_logging("api-gateway", settings.log_level)
init_telemetry("api-gateway", settings.otel_enabled)

app = FastAPI(
    title="Autonomous Incident & Knowledge Copilot — API Gateway",
    version="1.0.0",
    description="Enterprise API Gateway with JWT Auth, RBAC, Rate Limiting, and Microservice Routing.",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(CorrelationIdMiddleware)
register_exception_handlers(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(incidents.router)
app.include_router(approvals.router)
app.include_router(dashboard.router)
