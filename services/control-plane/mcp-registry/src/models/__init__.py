"""Database models for the MCP Registry.

Note: no column is named `metadata`. SQLAlchemy's DeclarativeBase
reserves that attribute name for the class's own table metadata;
naming a column `metadata` raises `InvalidRequestError: Attribute name
'metadata' is reserved` at class-definition time. Free-form key/value
data uses `extra_metadata` instead.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def _utcnow() -> datetime:
    """Current UTC time, used as a SQLAlchemy column default."""
    return datetime.now(timezone.utc)


class MCPServer(Base):
    """A registered MCP server.

    Mirrors the shape of services/control-plane/agent-registry's Agent model
    (ownership, tags, health) so the two registries are consistent for
    anyone browsing both, while being scoped to MCP-specific fields
    (endpoint URL, transport, auth type) instead of agent-specific ones.
    """

    __tablename__ = "mcp_servers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=False)
    current_version = Column(String(50), nullable=False)

    # Connection
    endpoint_url = Column(String(2048), nullable=False)
    transport = Column(String(50), nullable=False, default="streamable-http")
    auth_type = Column(String(50), nullable=False, default="none")

    # Ownership
    owner_id = Column(String(255), nullable=False, index=True)
    owner_name = Column(String(255), nullable=False)
    owner_email = Column(String(255), nullable=False)
    team = Column(String(255), nullable=True, index=True)

    # Health
    health_status = Column(String(50), default="unknown", nullable=False)
    health_checked_at = Column(DateTime(timezone=True), nullable=True)
    health_message = Column(Text, nullable=True)

    # Discovery
    tags = Column(ARRAY(String), default=list, nullable=False)
    extra_metadata = Column(JSON, default=dict, nullable=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    versions = relationship("MCPServerVersion", back_populates="server", cascade="all, delete-orphan")
    tools = relationship("MCPTool", back_populates="server", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_mcp_servers_owner_id", "owner_id"),
        Index("idx_mcp_servers_team", "team"),
        Index("idx_mcp_servers_created_at", "created_at"),
        Index("idx_mcp_servers_tags", "tags", postgresql_using="gin"),
    )


class MCPServerVersion(Base):
    """Version history for a registered MCP server."""

    __tablename__ = "mcp_server_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("mcp_servers.id", ondelete="CASCADE"), nullable=False)
    version = Column(String(50), nullable=False)
    is_stable = Column(Boolean, default=True, nullable=False)
    changelog = Column(Text, nullable=True)
    released_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    server = relationship("MCPServer", back_populates="versions")

    __table_args__ = (
        Index("idx_mcp_server_versions_server_id", "server_id"),
        Index("idx_mcp_server_versions_unique", "server_id", "version", unique=True),
        Index("idx_mcp_server_versions_released_at", "released_at"),
    )


class MCPTool(Base):
    """A tool exposed by a specific version of a registered MCP server.

    Tools are versioned implicitly through server_version: re-registering
    a server with a new version replaces its tool rows for that version,
    so `search_tools` can filter to only the current version's tools
    while still allowing historical lookups by an explicit version.
    """

    __tablename__ = "mcp_tools"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    server_id = Column(UUID(as_uuid=True), ForeignKey("mcp_servers.id", ondelete="CASCADE"), nullable=False)
    server_version = Column(String(50), nullable=False)

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    input_schema = Column(JSON, default=dict, nullable=False)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    server = relationship("MCPServer", back_populates="tools")

    __table_args__ = (
        Index("idx_mcp_tools_server_id", "server_id"),
        Index("idx_mcp_tools_name", "name"),
        Index(
            "idx_mcp_tools_unique_per_version",
            "server_id",
            "server_version",
            "name",
            unique=True,
        ),
    )


__all__ = ["Base", "MCPServer", "MCPServerVersion", "MCPTool"]
