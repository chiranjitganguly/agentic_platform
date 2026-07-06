"""Database models for the Artifact Service.

The artifact catalog lives in PostgreSQL; the actual bytes live in
MinIO. This split exists because MinIO (like any S3-compatible store)
has no efficient way to search/filter objects by arbitrary custom
metadata or list them scoped by owner across a whole bucket -- it's an
object store, not a queryable database. The catalog is the searchable
index; MinIO is the blob storage.

Note: no column is named `metadata`. SQLAlchemy's DeclarativeBase
reserves that attribute name for the class's own table metadata; a
column named `metadata` raises `InvalidRequestError: Attribute name
'metadata' is reserved` at class-definition time (a real bug found and
avoided in services/control-plane/agent-registry during an earlier session
of this project). Free-form key/value data uses `extra_metadata` instead.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Column, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def _utcnow() -> datetime:
    """Current UTC time, used as a SQLAlchemy column default."""
    return datetime.now(timezone.utc)


class Artifact(Base):
    """Catalog entry for an object stored in MinIO.

    `object_key` is the actual MinIO object name (bucket is fixed per
    deployment, see Settings.minio_bucket); everything else here is
    searchable metadata about that object that MinIO itself can't
    efficiently query.
    """

    __tablename__ = "artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    object_key = Column(String(1024), unique=True, nullable=False, index=True)

    filename = Column(String(255), nullable=False)
    content_type = Column(String(255), nullable=False, default="application/octet-stream")
    size_bytes = Column(BigInteger, nullable=False)
    checksum_md5 = Column(String(64), nullable=True)

    # Ownership / scoping, both nullable for the same reason as
    # long-term memory's scoping fields (see memory-service): an
    # artifact can belong to just an agent, just a user, or both.
    agent_id = Column(String(255), nullable=True, index=True)
    user_id = Column(String(255), nullable=True, index=True)

    # Freeform categorization, e.g. "workflow-output", "user-upload", "log".
    category = Column(String(100), nullable=False, default="general")
    tags = Column(ARRAY(String), default=list, nullable=False)
    extra_metadata = Column(JSON, default=dict, nullable=False)

    description = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    __table_args__ = (
        Index("idx_artifacts_agent_id", "agent_id"),
        Index("idx_artifacts_user_id", "user_id"),
        Index("idx_artifacts_category", "category"),
        Index("idx_artifacts_created_at", "created_at"),
        Index("idx_artifacts_tags", "tags", postgresql_using="gin"),
    )


__all__ = ["Base", "Artifact"]
