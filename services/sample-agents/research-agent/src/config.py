"""Configuration for Research Agent."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Research Agent configuration."""

    app_name: str = "research-agent"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # LLM Configuration (via LiteLLM)
    litellm_proxy_url: str = "http://localhost:8001"
    litellm_model: str = "gpt-4"
    max_iterations: int = 10

    # Tool Configuration
    mcp_gateway_url: str = "http://localhost:8002"
    tavily_api_key: str = ""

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
