"""Centralized configuration via environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_env: str = "development"
    log_level: str = "INFO"
    mock_llm_mode: bool = True
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Security & JWT
    jwt_secret_key: str = "dev-insecure-secret-change-in-production-min-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Database
    database_url: str = (
        "postgresql+psycopg://copilot_user:copilot_dev_password@localhost:5432/incident_copilot"
    )
    database_readonly_url: str = (
        "postgresql+psycopg://copilot_readonly:copilot_readonly_password@localhost:5432/incident_copilot"
    )

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    semantic_cache_ttl_seconds: int = 3600
    semantic_cache_similarity_threshold: float = 0.92

    # RabbitMQ
    rabbitmq_url: str = "amqp://copilot_mq:copilot_mq_password@localhost:5672/"

    # Storage
    storage_backend: str = "local"
    local_storage_path: str = "./storage/documents"
    s3_bucket_name: str = ""
    aws_region: str = "us-east-1"

    # LLM Providers
    primary_llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"

    # Embeddings & Reranking
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    use_local_embeddings: bool = True

    # Internal Service URLs
    api_gateway_url: str = "http://localhost:8000"
    ingestion_service_url: str = "http://localhost:8001"
    agent_orchestrator_url: str = "http://localhost:8002"
    tool_gateway_url: str = "http://localhost:8003"
    ticket_service_url: str = "http://localhost:8004"
    log_service_url: str = "http://localhost:8005"
    mcp_ticketing_url: str = "http://localhost:8011/sse"
    mcp_log_lookup_url: str = "http://localhost:8012/sse"
    mcp_db_reader_url: str = "http://localhost:8013/sse"

    # Observability
    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    langsmith_tracing: bool = False
    langsmith_api_key: str = ""
    langsmith_project: str = "autonomous-incident-copilot"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
