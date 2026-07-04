"""Configuration for Google ADK Agent."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Google ADK Agent configuration."""

    app_name: str = "google-adk-agent"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # Google API
    google_api_key: str = ""
    google_project_id: str = ""
    google_model: str = "gemini-pro"

    # Service URLs
    litellm_proxy_url: str = "http://localhost:8001"
    mcp_gateway_url: str = "http://localhost:8002"

    # Observability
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
