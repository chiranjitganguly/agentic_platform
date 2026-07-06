"""Gateway configuration."""

from typing import Dict
from pydantic import BaseModel, Field


class ServiceRoute(BaseModel):
    """Route configuration for a backend service."""

    name: str = Field(..., description="Service name")
    base_url: str = Field(..., description="Service base URL")
    prefix: str = Field(..., description="URL path prefix for routing")
    timeout: int = Field(default=30, description="Request timeout in seconds")
    health_check_path: str = Field(default="/health/live", description="Health check endpoint")
    enabled: bool = Field(default=True, description="Whether this service is enabled")


class GatewayConfig(BaseModel):
    """API Gateway configuration."""

    services: Dict[str, ServiceRoute] = Field(default_factory=dict)
    rate_limit_requests: int = Field(default=1000, description="Requests per minute")
    request_size_limit: int = Field(default=100 * 1024 * 1024, description="Max request size (100MB)")
    enable_compression: bool = Field(default=True)
    compression_threshold: int = Field(default=1024, description="Min bytes to compress")

    @classmethod
    def from_services(cls) -> "GatewayConfig":
        """Create configuration from environment."""
        import os

        services = {
            "platform-api": ServiceRoute(
                name="platform-api",
                base_url=os.getenv("PLATFORM_API_URL", "http://platform-api:8000"),
                prefix="/api/v1",
                health_check_path="/health/live",
            ),
            "agent-registry": ServiceRoute(
                name="agent-registry",
                base_url=os.getenv("AGENT_REGISTRY_URL", "http://agent-registry:8000"),
                prefix="/api/v1",
                health_check_path="/health/live",
            ),
            "litellm": ServiceRoute(
                name="litellm",
                base_url=os.getenv("LITELLM_SERVICE_URL", "http://litellm-service:8001"),
                prefix="/v1",
                timeout=300,  # LLM calls can be slow
                health_check_path="/health/live",
            ),
            "mcp-gateway": ServiceRoute(
                name="mcp-gateway",
                base_url=os.getenv("MCP_GATEWAY_URL", "http://mcp-gateway:8000"),
                prefix="/api/v1",
            ),
            "mcp-registry": ServiceRoute(
                name="mcp-registry",
                base_url=os.getenv("MCP_REGISTRY_URL", "http://mcp-registry:8000"),
                prefix="/api/v1",
                health_check_path="/health/live",
            ),
        }

        return cls(services=services)


def get_gateway_config() -> GatewayConfig:
    """Get gateway configuration."""
    return GatewayConfig.from_services()


__all__ = ["ServiceRoute", "GatewayConfig", "get_gateway_config"]
