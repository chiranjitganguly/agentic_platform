"""Database models for Agent Registry."""

from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Float, String, Text, Boolean, Integer, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import UUID, ARRAY

import uuid

Base = declarative_base()


class Agent(Base):
    """Agent registry entry."""

    __tablename__ = "agents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, nullable=False, index=True)
    description = Column(Text, nullable=False)
    current_version = Column(String(50), nullable=False)

    # Ownership
    owner_id = Column(String(255), nullable=False, index=True)
    owner_name = Column(String(255), nullable=False)
    owner_email = Column(String(255), nullable=False)
    team = Column(String(255), nullable=True, index=True)

    # Health
    health_status = Column(String(50), default="healthy", nullable=False)
    health_checked_at = Column(DateTime, nullable=True)
    uptime_percentage = Column(Float, default=100.0, nullable=False)
    health_message = Column(Text, nullable=True)

    # Capabilities and tags
    capabilities = Column(ARRAY(String), default=[], nullable=False)
    tags = Column(ARRAY(String), default=[], nullable=False)

    # Free-form metadata. Not named `metadata` -- SQLAlchemy's Declarative
    # API reserves that attribute name for the class's own table metadata;
    # a column named `metadata` raises `InvalidRequestError: Attribute
    # name 'metadata' is reserved` at class-definition time, confirmed by
    # reproduction (this bug meant the service could never actually start
    # against a real database).
    extra_metadata = Column(JSON, default={}, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Indexes for common queries
    __table_args__ = (
        Index("idx_agents_owner_id", "owner_id"),
        Index("idx_agents_team", "team"),
        Index("idx_agents_created_at", "created_at"),
        Index("idx_agents_tags", "tags", postgresql_using="gin"),
        Index("idx_agents_capabilities", "capabilities", postgresql_using="gin"),
    )


class AgentVersion(Base):
    """Agent version history."""

    __tablename__ = "agent_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    is_stable = Column(Boolean, default=True, nullable=False)
    changelog = Column(Text, nullable=True)
    released_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    download_count = Column(Integer, default=0, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Indexes
    __table_args__ = (
        Index("idx_agent_versions_agent_id", "agent_id"),
        Index("idx_agent_versions_version", "agent_id", "version", unique=True),
        Index("idx_agent_versions_released_at", "released_at"),
    )


__all__ = ["Agent", "AgentVersion", "Base"]
