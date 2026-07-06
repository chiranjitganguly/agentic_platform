"""API schemas for Agent Registry."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class AgentVersionSchema(BaseModel):
    """Agent version information."""

    version: str = Field(..., description="Semantic version (e.g., 1.0.0)")
    released_at: datetime = Field(..., description="Release timestamp")
    is_stable: bool = Field(default=True, description="Whether this is a stable release")
    changelog: str | None = Field(None, description="Version-specific changelog")


class HealthStatusSchema(BaseModel):
    """Agent health status."""

    status: str = Field(..., description="Status (healthy, degraded, unhealthy)")
    last_checked_at: datetime = Field(..., description="Last health check timestamp")
    uptime_percentage: float = Field(..., description="Uptime percentage (0-100)")
    message: str | None = Field(None, description="Status message")


class AgentOwnershipSchema(BaseModel):
    """Agent ownership information."""

    owner_id: str = Field(..., description="Owner user ID")
    owner_name: str = Field(..., description="Owner name")
    owner_email: str = Field(..., description="Owner email")
    team: str | None = Field(None, description="Team responsible for agent")


class RegisterAgentRequest(BaseModel):
    """Request to register a new agent."""

    name: str = Field(..., description="Agent name (unique)")
    version: str = Field(..., description="Initial version")
    description: str = Field(..., description="Agent description")
    owner_id: str = Field(..., description="Owner user ID")
    owner_name: str = Field(..., description="Owner name")
    owner_email: str = Field(..., description="Owner email")
    team: str | None = Field(None, description="Team responsible")
    capabilities: list[str] = Field(default_factory=list, description="Agent capabilities")
    tags: list[str] = Field(default_factory=list, description="Searchable tags")
    extra_metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class AgentResponse(BaseModel):
    """Agent information response."""

    id: str = Field(..., description="Agent ID (UUID)")
    name: str = Field(..., description="Agent name")
    description: str = Field(..., description="Agent description")
    current_version: AgentVersionSchema = Field(..., description="Current version")
    ownership: AgentOwnershipSchema = Field(..., description="Ownership info")
    health_status: HealthStatusSchema = Field(..., description="Health status")
    capabilities: list[str] = Field(..., description="Capabilities")
    tags: list[str] = Field(..., description="Tags")
    extra_metadata: dict[str, Any] = Field(..., description="Metadata")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class UpdateAgentRequest(BaseModel):
    """Request to update agent metadata."""

    description: str | None = Field(None, description="New description")
    capabilities: list[str] | None = Field(None, description="Updated capabilities")
    tags: list[str] | None = Field(None, description="Updated tags")
    extra_metadata: dict[str, Any] | None = Field(None, description="Updated metadata")


class PublishVersionRequest(BaseModel):
    """Request to publish a new agent version."""

    version: str = Field(..., description="New version (semantic versioning)")
    is_stable: bool = Field(default=True, description="Is stable release?")
    changelog: str | None = Field(None, description="Version changelog")


class SearchAgentsRequest(BaseModel):
    """Request to search agents."""

    query: str | None = Field(None, description="Search query")
    tags: list[str] | None = Field(None, description="Filter by tags")
    capabilities: list[str] | None = Field(None, description="Filter by capabilities")
    owner_id: str | None = Field(None, description="Filter by owner")
    limit: int = Field(default=50, ge=1, le=100, description="Result limit")
    offset: int = Field(default=0, ge=0, description="Result offset")


class SearchResultsResponse(BaseModel):
    """Search results response."""

    total: int = Field(..., description="Total results")
    limit: int = Field(..., description="Result limit")
    offset: int = Field(..., description="Result offset")
    agents: list[AgentResponse] = Field(..., description="Agent results")


__all__ = [
    "AgentVersionSchema",
    "HealthStatusSchema",
    "AgentOwnershipSchema",
    "RegisterAgentRequest",
    "AgentResponse",
    "UpdateAgentRequest",
    "PublishVersionRequest",
    "SearchAgentsRequest",
    "SearchResultsResponse",
]
