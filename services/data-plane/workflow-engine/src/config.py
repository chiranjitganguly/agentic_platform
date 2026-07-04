"""Configuration for Workflow Engine service."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Workflow Engine configuration."""

    app_name: str = "workflow-engine"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    database_url: str = "postgresql://user:password@localhost:5432/db"
    redis_url: str = "redis://localhost:6379"

    temporal_host: str = "localhost"
    temporal_port: int = 7233
    temporal_namespace: str = "default"

    otel_enabled: bool = True
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    jaeger_agent_host: str = "localhost"
    jaeger_agent_port: int = 6831

    class Config:
        """Pydantic config."""

        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


def get_settings() -> Settings:
    """Get settings."""
    return Settings()
