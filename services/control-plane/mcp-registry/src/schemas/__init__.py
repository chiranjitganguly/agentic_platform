"""API request/response schemas for the MCP Registry."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ServerVersionSchema(BaseModel):
    """A single version entry for a registered MCP server."""

    version: str = Field(..., description="Semantic version (e.g., 1.0.0)")
    released_at: datetime = Field(..., description="Release timestamp")
    is_stable: bool = Field(default=True, description="Whether this is a stable release")
    changelog: Optional[str] = Field(None, description="Version-specific changelog")


class ServerOwnershipSchema(BaseModel):
    """Ownership information for a registered MCP server."""

    owner_id: str = Field(..., description="Owner user ID")
    owner_name: str = Field(..., description="Owner name")
    owner_email: str = Field(..., description="Owner email")
    team: Optional[str] = Field(None, description="Team responsible for the server")


class ServerHealthSchema(BaseModel):
    """Health status for a registered MCP server."""

    status: str = Field(..., description="Status: unknown, healthy, degraded, unreachable")
    checked_at: Optional[datetime] = Field(None, description="Last health check timestamp")
    message: Optional[str] = Field(None, description="Status message")


class ToolMetadataSchema(BaseModel):
    """Metadata for a single tool exposed by a registered MCP server."""

    tool_id: str = Field(..., description="Namespaced tool ID: '{server_name}.{tool_name}'")
    server_id: str = Field(..., description="ID of the owning server")
    server_name: str = Field(..., description="Name of the owning server")
    server_version: str = Field(..., description="Server version this tool was registered under")
    name: str = Field(..., description="Tool name as exposed by the server")
    description: Optional[str] = Field(None, description="Tool description")
    input_schema: dict[str, Any] = Field(default_factory=dict, description="JSON Schema for tool arguments")


class RegisterToolInput(BaseModel):
    """Tool metadata supplied at registration time (by the caller, not discovered live).

    The registry stores whatever tool metadata the caller declares
    rather than connecting to the server itself to discover tools; live
    discovery/invocation is the MCP Gateway's job. This keeps the two
    services' responsibilities distinct: the Gateway is the runtime
    path (auth, invocation, retries), the Registry is the catalog
    (what exists, who owns it, which version, searchable by whom).
    """

    name: str = Field(..., description="Tool name")
    description: Optional[str] = Field(None, description="Tool description")
    input_schema: dict[str, Any] = Field(default_factory=dict, description="JSON Schema for tool arguments")


class RegisterServerRequest(BaseModel):
    """Request to register a new MCP server."""

    name: str = Field(..., description="Server name (unique)")
    version: str = Field(..., description="Initial version")
    description: str = Field(..., description="Server description")
    endpoint_url: str = Field(..., description="MCP server endpoint URL")
    transport: str = Field(default="streamable-http", description="MCP transport type")
    auth_type: str = Field(default="none", description="Authentication type: none, api_key, oauth")
    owner_id: str = Field(..., description="Owner user ID")
    owner_name: str = Field(..., description="Owner name")
    owner_email: str = Field(..., description="Owner email")
    team: Optional[str] = Field(None, description="Team responsible")
    tags: list[str] = Field(default_factory=list, description="Searchable tags")
    extra_metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
    tools: list[RegisterToolInput] = Field(default_factory=list, description="Tools exposed by this server/version")


class ServerResponse(BaseModel):
    """MCP server details."""

    id: str = Field(..., description="Server ID (UUID)")
    name: str = Field(..., description="Server name")
    description: str = Field(..., description="Server description")
    endpoint_url: str = Field(..., description="MCP server endpoint URL")
    transport: str = Field(..., description="MCP transport type")
    auth_type: str = Field(..., description="Authentication type")
    current_version: ServerVersionSchema = Field(..., description="Current version")
    ownership: ServerOwnershipSchema = Field(..., description="Ownership info")
    health: ServerHealthSchema = Field(..., description="Health status")
    tags: list[str] = Field(..., description="Tags")
    extra_metadata: dict[str, Any] = Field(..., description="Additional metadata")
    tool_count: int = Field(..., description="Number of tools registered for the current version")
    created_at: datetime = Field(..., description="Registration timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class UpdateServerRequest(BaseModel):
    """Request to update mutable MCP server metadata (not version/tools)."""

    description: Optional[str] = Field(None, description="New description")
    endpoint_url: Optional[str] = Field(None, description="New endpoint URL")
    tags: Optional[list[str]] = Field(None, description="Updated tags")
    extra_metadata: Optional[dict[str, Any]] = Field(None, description="Updated metadata")


class PublishVersionRequest(BaseModel):
    """Request to publish a new version of an already-registered server.

    Publishing a version replaces the server's current tool catalog
    with the tools supplied here, reflecting that a new version may add,
    remove, or change tool schemas.
    """

    version: str = Field(..., description="New version (semantic versioning)")
    is_stable: bool = Field(default=True, description="Whether this is a stable release")
    changelog: Optional[str] = Field(None, description="Version changelog")
    tools: list[RegisterToolInput] = Field(default_factory=list, description="Tools exposed by this version")


class HealthUpdateRequest(BaseModel):
    """Request to update a server's health status."""

    status: str = Field(..., description="Status: healthy, degraded, unreachable")
    message: Optional[str] = Field(None, description="Status message")


class SearchServersRequest(BaseModel):
    """Query parameters for searching registered servers."""

    query: Optional[str] = Field(None, description="Free-text search across name/description")
    tags: Optional[list[str]] = Field(None, description="Filter by tags (all must match)")
    owner_id: Optional[str] = Field(None, description="Filter by owner")
    limit: int = Field(default=50, ge=1, le=100, description="Result limit")
    offset: int = Field(default=0, ge=0, description="Result offset")


class SearchServersResponse(BaseModel):
    """Paginated server search results."""

    total: int = Field(..., description="Total matching servers")
    limit: int = Field(..., description="Result limit")
    offset: int = Field(..., description="Result offset")
    servers: list[ServerResponse] = Field(..., description="Matching servers")


class SearchToolsRequest(BaseModel):
    """Query parameters for searching tools across all registered servers."""

    query: Optional[str] = Field(None, description="Free-text search across tool name/description")
    server_id: Optional[str] = Field(None, description="Filter to a single server")
    limit: int = Field(default=50, ge=1, le=100, description="Result limit")
    offset: int = Field(default=0, ge=0, description="Result offset")


class SearchToolsResponse(BaseModel):
    """Paginated tool search results."""

    total: int = Field(..., description="Total matching tools")
    limit: int = Field(..., description="Result limit")
    offset: int = Field(..., description="Result offset")
    tools: list[ToolMetadataSchema] = Field(..., description="Matching tools")


class VersionHistoryResponse(BaseModel):
    """Full version history for a server."""

    server_id: str = Field(..., description="Server ID")
    versions: list[ServerVersionSchema] = Field(..., description="All published versions, newest first")


__all__ = [
    "ServerVersionSchema",
    "ServerOwnershipSchema",
    "ServerHealthSchema",
    "ToolMetadataSchema",
    "RegisterToolInput",
    "RegisterServerRequest",
    "ServerResponse",
    "UpdateServerRequest",
    "PublishVersionRequest",
    "HealthUpdateRequest",
    "SearchServersRequest",
    "SearchServersResponse",
    "SearchToolsRequest",
    "SearchToolsResponse",
    "VersionHistoryResponse",
]
