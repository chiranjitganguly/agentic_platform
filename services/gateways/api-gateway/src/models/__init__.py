"""Models for API Gateway."""

from enum import Enum
from typing import Any, Dict, Optional
from datetime import datetime

from pydantic import BaseModel, Field

from platform_sdk import HealthResponse


class RouteType(str, Enum):
    """Route types supported by gateway."""

    PLATFORM_API = "platform-api"
    AGENT_REGISTRY = "agent-registry"
    LITELLM_PROXY = "litellm-proxy"
    MCP_GATEWAY = "mcp-gateway"


class GatewayHealthResponse(HealthResponse):
    """Gateway health response with upstream service status."""

    upstream_services: Dict[str, bool] = Field(..., description="Upstream service health status")


class RouteMetrics(BaseModel):
    """Metrics for a route."""

    route: str = Field(..., description="Route path")
    requests_total: int = Field(..., description="Total requests")
    errors_total: int = Field(..., description="Total errors")
    response_time_ms: float = Field(..., description="Average response time in ms")


__all__ = [
    "RouteType",
    "GatewayHealthResponse",
    "RouteMetrics",
]
