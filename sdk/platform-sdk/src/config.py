"""Centralized configuration for all platform services."""

from typing import Literal

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Platform-wide configuration using Pydantic Settings.

    All configuration is loaded from environment variables with optional .env file fallback.
    Follows Twelve-Factor App principles.
    """

    # Application
    app_name: str = "agent-platform-service"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    version: str = "0.1.0"

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_workers: int = 4
    api_timeout: int = 30

    # Database (PostgreSQL)
    database_url: str = "postgresql://user:password@localhost:5432/agent_platform"
    database_pool_size: int = 20
    database_max_overflow: int = 10
    database_echo: bool = False
    database_pool_pre_ping: bool = True

    # Redis
    redis_url: str = "redis://localhost:6379"
    redis_password: str = ""
    redis_db: int = 0
    redis_timeout: int = 5

    # MinIO
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "agent-platform"
    minio_secure: bool = False

    # Kafka
    kafka_bootstrap_servers: list[str] = ["localhost:9092"]
    kafka_group_id: str = "agent-platform"
    kafka_auto_offset_reset: str = "earliest"
    kafka_max_poll_records: int = 500

    # LiteLLM (points at litellm-service, the platform's LiteLLM implementation).
    # Kong is the platform's sole API Gateway -- in Docker Compose and
    # Kubernetes this is always overridden via env var to Kong's proxy
    # (e.g. http://kong:8000/litellm), never litellm-service's own
    # hostname directly. The localhost default here is only ever used
    # when running a service on the host outside any container network.
    litellm_service_url: str = "http://localhost:8001"
    litellm_master_key: str = ""
    litellm_timeout: int = 60
    litellm_retries: int = 3

    # Temporal
    temporal_host: str = "localhost"
    temporal_port: int = 7233
    temporal_namespace: str = "default"
    temporal_queue: str = "default"

    # MCP Gateway. Same Kong-routing convention as litellm_service_url above.
    mcp_gateway_url: str = "http://localhost:8002"
    mcp_gateway_timeout: int = 30

    # Security
    secret_key: str = "dev-secret-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    # JWT
    jwt_issuer: str = "agent-platform"
    jwt_audience: str = "agent-platform-api"

    # Vault
    vault_enabled: bool = False
    vault_addr: str = "http://localhost:8200"
    vault_token: str = ""
    vault_mount_point: str = "secret"

    # OpenTelemetry
    otel_enabled: bool = True
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    otel_service_name: str = "agent-platform-service"
    otel_sampler_type: str = "always_on"
    otel_sample_rate: float = 1.0

    # Jaeger
    jaeger_enabled: bool = True
    jaeger_agent_host: str = "localhost"
    jaeger_agent_port: int = 6831
    jaeger_sampler_type: str = "const"
    jaeger_sampler_param: float = 1.0

    # Prometheus
    prometheus_enabled: bool = True
    prometheus_port: int = 8000

    # Langfuse (LLM observability, wired at the litellm-service choke point)
    langfuse_enabled: bool = False
    langfuse_host: str = "http://localhost:3002"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""

    # Logging
    log_format: str = "json"  # "json" or "text"
    log_to_file: bool = False
    log_file_path: str = "logs/app.log"

    class Config:
        """Pydantic configuration."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"

    def is_production(self) -> bool:
        """Check if running in production."""
        return self.environment == "production"

    def is_development(self) -> bool:
        """Check if running in development."""
        return self.environment == "development"

    def is_staging(self) -> bool:
        """Check if running in staging."""
        return self.environment == "staging"


def get_settings() -> Settings:
    """Get platform settings singleton.

    Returns:
        Settings instance configured from environment variables
    """
    return Settings()
