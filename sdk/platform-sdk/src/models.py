"""Common shared models across the platform."""

from typing import Any, Optional

from pydantic import BaseModel, Field


class AgentCard(BaseModel):
    """Standard agent metadata card for discovery."""

    name: str = Field(..., description="Agent name")
    version: str = Field(..., description="Agent version")
    description: str = Field(..., description="Agent description")
    author: str = Field(..., description="Agent author")
    capabilities: list[str] = Field(default_factory=list, description="Agent capabilities")
    input_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="Input schema (JSON Schema)",
    )
    output_schema: dict[str, Any] = Field(
        default_factory=dict,
        description="Output schema (JSON Schema)",
    )
    required_tools: list[str] = Field(
        default_factory=list,
        description="Required tools/capabilities",
    )
    supported_models: list[str] = Field(
        default_factory=list,
        description="Supported LLM models",
    )


class HealthResponse(BaseModel):
    """Standard health check response."""

    status: str = Field(..., description="Health status (healthy, degraded, unhealthy)")
    message: Optional[str] = Field(None, description="Optional status message")
    checks: dict[str, bool] = Field(
        default_factory=dict,
        description="Individual component health checks",
    )


class ErrorResponse(BaseModel):
    """Standard error response."""

    error: str = Field(..., description="Error message")
    code: str = Field(..., description="Error code")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional error details",
    )


class PaginationMeta(BaseModel):
    """Pagination metadata."""

    total: int = Field(..., description="Total items")
    page: int = Field(..., description="Current page")
    page_size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper."""

    data: list[Any] = Field(..., description="Response data")
    meta: PaginationMeta = Field(..., description="Pagination metadata")


class RequestContext(BaseModel):
    """HTTP request context for tracing."""

    request_id: str = Field(..., description="Unique request ID")
    user_id: Optional[str] = Field(None, description="Authenticated user ID")
    correlation_id: Optional[str] = Field(None, description="Correlation ID for tracing")
    timestamp: str = Field(..., description="Request timestamp (ISO 8601)")


class MessagePayload(BaseModel):
    """Standard message payload for event streaming."""

    id: str = Field(..., description="Message ID")
    type: str = Field(..., description="Message type")
    timestamp: str = Field(..., description="Message timestamp (ISO 8601)")
    data: dict[str, Any] = Field(..., description="Message data")
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Message metadata",
    )
