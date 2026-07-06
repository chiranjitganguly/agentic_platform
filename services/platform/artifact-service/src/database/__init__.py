"""Catalog storage for the Artifact Service (PostgreSQL).

The actual object bytes live in MinIO (see src/storage.py); this module
only manages the searchable catalog entries describing them.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from platform_sdk import PostgreSQLPool, get_logger

from src.models import Artifact, Base
from src.schemas import ArtifactResponse, UpdateArtifactRequest

logger = get_logger(__name__)


async def initialize_schema(pool: PostgreSQLPool) -> None:
    """Create all tables if they don't already exist. Safe to call on every startup."""
    async with pool.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("artifact_service_schema_initialized")


class ArtifactAlreadyExistsError(Exception):
    """Raised when registering an artifact whose object_key is already cataloged."""


class ArtifactCatalog:
    """Repository for artifact catalog entries: registration, lookup, search, updates."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the catalog.

        Args:
            session: Database session for this unit of work
        """
        self.session = session

    async def register(
        self,
        object_key: str,
        filename: str,
        content_type: str,
        size_bytes: int,
        checksum_md5: Optional[str],
        agent_id: Optional[str],
        user_id: Optional[str],
        category: str,
        tags: list[str],
        extra_metadata: dict,
        description: Optional[str],
    ) -> ArtifactResponse:
        """Register a catalog entry for an artifact.

        Args:
            object_key: The MinIO object name (must be unique)
            filename: Original/display filename
            content_type: MIME type
            size_bytes: Object size in bytes
            checksum_md5: MD5 checksum, if known
            agent_id: Owning agent, if scoped to one
            user_id: Owning user, if scoped to one
            category: Freeform category label
            tags: Searchable tags
            extra_metadata: Additional structured metadata
            description: Human-readable description

        Returns:
            The registered artifact

        Raises:
            ArtifactAlreadyExistsError: object_key is already cataloged
        """
        existing = await self._get_by_object_key(object_key)
        if existing is not None:
            raise ArtifactAlreadyExistsError(f"Artifact already registered for object key: {object_key}")

        artifact = Artifact(
            id=uuid.uuid4(),
            object_key=object_key,
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
            checksum_md5=checksum_md5,
            agent_id=agent_id,
            user_id=user_id,
            category=category,
            tags=tags,
            extra_metadata=extra_metadata,
            description=description,
        )
        self.session.add(artifact)
        await self.session.commit()

        logger.info("artifact_registered", artifact_id=str(artifact.id), object_key=object_key, size_bytes=size_bytes)
        return self._to_response(artifact)

    async def get(self, artifact_id: str) -> Optional[ArtifactResponse]:
        """Get an artifact's catalog entry by ID.

        Args:
            artifact_id: Artifact ID

        Returns:
            The artifact, or None if not found or artifact_id isn't a valid UUID
        """
        artifact = await self._get_by_id(artifact_id)
        return self._to_response(artifact) if artifact is not None else None

    async def get_by_object_key(self, object_key: str) -> Optional[ArtifactResponse]:
        """Get an artifact's catalog entry by its MinIO object key.

        Args:
            object_key: MinIO object name

        Returns:
            The artifact, or None if not found
        """
        artifact = await self._get_by_object_key(object_key)
        return self._to_response(artifact) if artifact is not None else None

    async def search(
        self,
        query: Optional[str] = None,
        agent_id: Optional[str] = None,
        user_id: Optional[str] = None,
        category: Optional[str] = None,
        tags: Optional[list[str]] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ArtifactResponse], int]:
        """Search the artifact catalog.

        Args:
            query: Free-text search across filename/description
            agent_id: Filter by owning agent
            user_id: Filter by owning user
            category: Filter by category
            tags: Filter by tags (artifact must have all of these)
            limit: Result page size
            offset: Result page offset

        Returns:
            Tuple of (matching artifacts for this page, total matching count)
        """
        conditions = []
        if query:
            conditions.append(
                or_(
                    Artifact.filename.ilike(f"%{query}%"),
                    Artifact.description.ilike(f"%{query}%"),
                )
            )
        if agent_id:
            conditions.append(Artifact.agent_id == agent_id)
        if user_id:
            conditions.append(Artifact.user_id == user_id)
        if category:
            conditions.append(Artifact.category == category)
        if tags:
            for tag in tags:
                conditions.append(Artifact.tags.contains([tag]))

        where_clause = and_(*conditions) if conditions else None

        count_stmt = select(func.count()).select_from(Artifact)
        if where_clause is not None:
            count_stmt = count_stmt.where(where_clause)
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = select(Artifact)
        if where_clause is not None:
            stmt = stmt.where(where_clause)
        stmt = stmt.order_by(Artifact.created_at.desc()).limit(limit).offset(offset)

        artifacts = (await self.session.execute(stmt)).scalars().all()
        return [self._to_response(a) for a in artifacts], total

    async def update(self, artifact_id: str, request: UpdateArtifactRequest) -> Optional[ArtifactResponse]:
        """Update an artifact's catalog metadata.

        Args:
            artifact_id: Artifact ID
            request: Fields to update; unset fields are left unchanged

        Returns:
            The updated artifact, or None if not found
        """
        artifact = await self._get_by_id(artifact_id)
        if artifact is None:
            return None

        updates = request.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(artifact, key, value)

        artifact.updated_at = datetime.now(timezone.utc)
        await self.session.commit()

        logger.info("artifact_updated", artifact_id=artifact_id, fields=list(updates.keys()))
        return self._to_response(artifact)

    async def delete(self, artifact_id: str) -> Optional[ArtifactResponse]:
        """Delete an artifact's catalog entry.

        Args:
            artifact_id: Artifact ID

        Returns:
            The deleted artifact's catalog entry (so the caller can also
            delete the underlying MinIO object using its object_key),
            or None if not found
        """
        artifact = await self._get_by_id(artifact_id)
        if artifact is None:
            return None

        response = self._to_response(artifact)
        await self.session.delete(artifact)
        await self.session.commit()

        logger.info("artifact_deleted", artifact_id=artifact_id, object_key=response.object_key)
        return response

    async def _get_by_id(self, artifact_id: str) -> Optional[Artifact]:
        """Look up an artifact ORM row by ID, tolerating invalid UUID strings."""
        try:
            artifact_uuid = uuid.UUID(artifact_id)
        except ValueError:
            return None

        stmt = select(Artifact).where(Artifact.id == artifact_uuid)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def _get_by_object_key(self, object_key: str) -> Optional[Artifact]:
        """Look up an artifact ORM row by its MinIO object key."""
        stmt = select(Artifact).where(Artifact.object_key == object_key)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    def _to_response(artifact: Artifact) -> ArtifactResponse:
        """Convert an Artifact ORM row to its response schema."""
        return ArtifactResponse(
            id=str(artifact.id),
            object_key=artifact.object_key,
            filename=artifact.filename,
            content_type=artifact.content_type,
            size_bytes=artifact.size_bytes,
            checksum_md5=artifact.checksum_md5,
            agent_id=artifact.agent_id,
            user_id=artifact.user_id,
            category=artifact.category,
            tags=artifact.tags,
            extra_metadata=artifact.extra_metadata,
            description=artifact.description,
            created_at=artifact.created_at,
            updated_at=artifact.updated_at,
        )


__all__ = ["initialize_schema", "ArtifactCatalog", "ArtifactAlreadyExistsError"]
