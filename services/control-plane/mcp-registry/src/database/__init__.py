"""Database access for the MCP Registry."""

import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator, Optional

from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from platform_sdk import Settings, get_logger

from src.models import Base, MCPServer, MCPServerVersion, MCPTool
from src.schemas import (
    HealthUpdateRequest,
    PublishVersionRequest,
    RegisterServerRequest,
    ServerHealthSchema,
    ServerOwnershipSchema,
    ServerResponse,
    ServerVersionSchema,
    ToolMetadataSchema,
    UpdateServerRequest,
)

logger = get_logger(__name__)


class Database:
    """Database connection manager."""

    def __init__(self, settings: Settings) -> None:
        """Initialize database.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.engine = None
        self.session_maker = None

    async def initialize(self) -> None:
        """Initialize the async database engine and create tables if missing."""
        async_url = self.settings.database_url.replace("postgresql://", "postgresql+asyncpg://")

        self.engine = create_async_engine(async_url, pool_size=10, max_overflow=5, echo=False)
        self.session_maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        logger.info("database_initialized")

    async def close(self) -> None:
        """Dispose of the database engine."""
        if self.engine:
            await self.engine.dispose()
            logger.info("database_closed")

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Yield a database session for a single unit of work."""
        async with self.session_maker() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    async def health_check(self) -> bool:
        """Check database connectivity.

        Returns:
            True if a trivial query succeeds
        """
        try:
            async with self.session_maker() as session:
                await session.execute(select(1))
            return True
        except Exception as e:  # noqa: BLE001 - health check must not raise
            logger.error("database_health_check_failed", error=str(e))
            return False


class ServerNotFoundError(Exception):
    """Raised when a referenced MCP server does not exist."""


class ServerAlreadyExistsError(Exception):
    """Raised when registering a server whose name is already taken."""


class MCPRegistryRepository:
    """Repository for MCP server/tool registration, discovery, and search."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the repository.

        Args:
            session: Database session for this unit of work
        """
        self.session = session

    async def register_server(self, request: RegisterServerRequest) -> ServerResponse:
        """Register a new MCP server, its initial version, and its tools.

        Args:
            request: Registration request

        Returns:
            The registered server

        Raises:
            ServerAlreadyExistsError: A server with this name is already registered
        """
        existing = await self._get_server_by_name(request.name)
        if existing is not None:
            raise ServerAlreadyExistsError(f"Server name already registered: {request.name}")

        server = MCPServer(
            id=uuid.uuid4(),
            name=request.name,
            description=request.description,
            current_version=request.version,
            endpoint_url=request.endpoint_url,
            transport=request.transport,
            auth_type=request.auth_type,
            owner_id=request.owner_id,
            owner_name=request.owner_name,
            owner_email=request.owner_email,
            team=request.team,
            tags=request.tags,
            extra_metadata=request.extra_metadata,
            health_status="unknown",
        )
        self.session.add(server)
        await self.session.flush()

        version = MCPServerVersion(
            server_id=server.id,
            version=request.version,
            is_stable=True,
        )
        self.session.add(version)

        for tool_input in request.tools:
            self.session.add(
                MCPTool(
                    server_id=server.id,
                    server_version=request.version,
                    name=tool_input.name,
                    description=tool_input.description,
                    input_schema=tool_input.input_schema,
                )
            )

        await self.session.commit()

        logger.info("server_registered", server_id=str(server.id), name=request.name, tool_count=len(request.tools))

        return await self._to_server_response(server, version)

    async def get_server(self, server_id: str) -> Optional[ServerResponse]:
        """Discover a server by ID.

        Args:
            server_id: Server ID

        Returns:
            The server, or None if not found or server_id is not a valid UUID
        """
        server = await self._get_server_by_id(server_id)
        if server is None:
            return None
        version = await self._get_current_version(server)
        return await self._to_server_response(server, version)

    async def get_server_by_name(self, name: str) -> Optional[ServerResponse]:
        """Discover a server by its unique name.

        Args:
            name: Server name

        Returns:
            The server, or None if not found
        """
        server = await self._get_server_by_name(name)
        if server is None:
            return None
        version = await self._get_current_version(server)
        return await self._to_server_response(server, version)

    async def search_servers(
        self,
        query: Optional[str] = None,
        tags: Optional[list[str]] = None,
        owner_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ServerResponse], int]:
        """Search registered servers.

        Args:
            query: Free-text search across name/description
            tags: Filter by tags (server must have all of these)
            owner_id: Filter by owner
            limit: Result page size
            offset: Result page offset

        Returns:
            Tuple of (matching servers for this page, total matching count)
        """
        conditions = []
        if query:
            conditions.append(
                or_(
                    MCPServer.name.ilike(f"%{query}%"),
                    MCPServer.description.ilike(f"%{query}%"),
                )
            )
        if owner_id:
            conditions.append(MCPServer.owner_id == owner_id)
        if tags:
            for tag in tags:
                conditions.append(MCPServer.tags.contains([tag]))

        where_clause = and_(*conditions) if conditions else None

        count_stmt = select(func.count()).select_from(MCPServer)
        if where_clause is not None:
            count_stmt = count_stmt.where(where_clause)
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = select(MCPServer)
        if where_clause is not None:
            stmt = stmt.where(where_clause)
        stmt = stmt.order_by(MCPServer.created_at.desc()).limit(limit).offset(offset)

        servers = (await self.session.execute(stmt)).scalars().all()

        responses = []
        for server in servers:
            version = await self._get_current_version(server)
            responses.append(await self._to_server_response(server, version))

        return responses, total

    async def search_tools(
        self,
        query: Optional[str] = None,
        server_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ToolMetadataSchema], int]:
        """Search tools across all registered servers, scoped to each server's current version.

        Args:
            query: Free-text search across tool name/description
            server_id: Restrict search to a single server
            limit: Result page size
            offset: Result page offset

        Returns:
            Tuple of (matching tools for this page, total matching count)
        """
        # Join tools to servers, restricting to each server's own current
        # version so old versions' tools don't shadow or duplicate current
        # ones in search results.
        conditions = [MCPTool.server_version == MCPServer.current_version]

        if query:
            conditions.append(
                or_(
                    MCPTool.name.ilike(f"%{query}%"),
                    MCPTool.description.ilike(f"%{query}%"),
                )
            )
        if server_id:
            try:
                conditions.append(MCPTool.server_id == uuid.UUID(server_id))
            except ValueError:
                return [], 0

        where_clause = and_(*conditions)

        count_stmt = select(func.count()).select_from(MCPTool).join(MCPServer).where(where_clause)
        total = (await self.session.execute(count_stmt)).scalar_one()

        stmt = (
            select(MCPTool, MCPServer)
            .join(MCPServer)
            .where(where_clause)
            .order_by(MCPTool.name)
            .limit(limit)
            .offset(offset)
        )
        rows = (await self.session.execute(stmt)).all()

        tools = [
            ToolMetadataSchema(
                tool_id=f"{server.name}.{tool.name}",
                server_id=str(server.id),
                server_name=server.name,
                server_version=tool.server_version,
                name=tool.name,
                description=tool.description,
                input_schema=tool.input_schema,
            )
            for tool, server in rows
        ]

        return tools, total

    async def publish_version(self, server_id: str, request: PublishVersionRequest) -> ServerResponse:
        """Publish a new version of a server, replacing its tool catalog.

        Args:
            server_id: Server ID
            request: New version details and its tool catalog

        Returns:
            The updated server

        Raises:
            ServerNotFoundError: No server with this ID is registered
        """
        server = await self._get_server_by_id(server_id)
        if server is None:
            raise ServerNotFoundError(f"Server not found: {server_id}")

        version = MCPServerVersion(
            server_id=server.id,
            version=request.version,
            is_stable=request.is_stable,
            changelog=request.changelog,
        )
        self.session.add(version)

        server.current_version = request.version
        server.updated_at = datetime.now(timezone.utc)

        for tool_input in request.tools:
            self.session.add(
                MCPTool(
                    server_id=server.id,
                    server_version=request.version,
                    name=tool_input.name,
                    description=tool_input.description,
                    input_schema=tool_input.input_schema,
                )
            )

        await self.session.commit()

        logger.info(
            "version_published",
            server_id=server_id,
            version=request.version,
            tool_count=len(request.tools),
        )

        return await self._to_server_response(server, version)

    async def get_version_history(self, server_id: str) -> Optional[list[ServerVersionSchema]]:
        """Get the full version history for a server, newest first.

        Args:
            server_id: Server ID

        Returns:
            List of versions, or None if the server doesn't exist
        """
        server = await self._get_server_by_id(server_id)
        if server is None:
            return None

        stmt = (
            select(MCPServerVersion)
            .where(MCPServerVersion.server_id == server.id)
            .order_by(MCPServerVersion.released_at.desc())
        )
        versions = (await self.session.execute(stmt)).scalars().all()

        return [
            ServerVersionSchema(
                version=v.version,
                released_at=v.released_at,
                is_stable=v.is_stable,
                changelog=v.changelog,
            )
            for v in versions
        ]

    async def update_server(self, server_id: str, request: UpdateServerRequest) -> Optional[ServerResponse]:
        """Update mutable server metadata (not version or tools).

        Args:
            server_id: Server ID
            request: Fields to update; unset fields are left unchanged

        Returns:
            The updated server, or None if not found
        """
        server = await self._get_server_by_id(server_id)
        if server is None:
            return None

        updates = request.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(server, key, value)

        server.updated_at = datetime.now(timezone.utc)
        await self.session.commit()

        logger.info("server_updated", server_id=server_id, fields=list(updates.keys()))

        version = await self._get_current_version(server)
        return await self._to_server_response(server, version)

    async def update_health(self, server_id: str, request: HealthUpdateRequest) -> bool:
        """Update a server's health status.

        Args:
            server_id: Server ID
            request: New health status

        Returns:
            True if the server was found and updated, False otherwise
        """
        server = await self._get_server_by_id(server_id)
        if server is None:
            return False

        server.health_status = request.status
        server.health_message = request.message
        server.health_checked_at = datetime.now(timezone.utc)

        await self.session.commit()
        return True

    async def delete_server(self, server_id: str) -> bool:
        """Delete a server and all of its versions and tools.

        Args:
            server_id: Server ID

        Returns:
            True if a server was found and deleted, False otherwise
        """
        server = await self._get_server_by_id(server_id)
        if server is None:
            return False

        await self.session.execute(delete(MCPServer).where(MCPServer.id == server.id))
        await self.session.commit()

        logger.info("server_deleted", server_id=server_id)
        return True

    async def _get_server_by_id(self, server_id: str) -> Optional[MCPServer]:
        """Look up a server ORM row by ID, tolerating invalid UUID strings."""
        try:
            server_uuid = uuid.UUID(server_id)
        except ValueError:
            return None

        stmt = select(MCPServer).where(MCPServer.id == server_uuid)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def _get_server_by_name(self, name: str) -> Optional[MCPServer]:
        """Look up a server ORM row by its unique name."""
        stmt = select(MCPServer).where(MCPServer.name == name)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def _get_current_version(self, server: MCPServer) -> MCPServerVersion:
        """Fetch the MCPServerVersion row matching a server's current_version.

        A server always has at least one version row created alongside
        it in register_server, so this should never return None in
        practice; if it somehow did, a clear error beats a silent
        AttributeError further up the call stack.
        """
        stmt = select(MCPServerVersion).where(
            and_(
                MCPServerVersion.server_id == server.id,
                MCPServerVersion.version == server.current_version,
            )
        )
        version = (await self.session.execute(stmt)).scalar_one_or_none()
        if version is None:
            raise RuntimeError(
                f"Data integrity error: server {server.id} has current_version "
                f"'{server.current_version}' but no matching MCPServerVersion row"
            )
        return version

    async def _to_server_response(self, server: MCPServer, version: MCPServerVersion) -> ServerResponse:
        """Assemble a ServerResponse from a server ORM row and its current version row."""
        count_stmt = (
            select(func.count())
            .select_from(MCPTool)
            .where(
                and_(
                    MCPTool.server_id == server.id,
                    MCPTool.server_version == server.current_version,
                )
            )
        )
        tool_count = (await self.session.execute(count_stmt)).scalar_one()

        return ServerResponse(
            id=str(server.id),
            name=server.name,
            description=server.description,
            endpoint_url=server.endpoint_url,
            transport=server.transport,
            auth_type=server.auth_type,
            current_version=ServerVersionSchema(
                version=version.version,
                released_at=version.released_at,
                is_stable=version.is_stable,
                changelog=version.changelog,
            ),
            ownership=ServerOwnershipSchema(
                owner_id=server.owner_id,
                owner_name=server.owner_name,
                owner_email=server.owner_email,
                team=server.team,
            ),
            health=ServerHealthSchema(
                status=server.health_status,
                checked_at=server.health_checked_at,
                message=server.health_message,
            ),
            tags=server.tags,
            extra_metadata=server.extra_metadata,
            tool_count=tool_count,
            created_at=server.created_at,
            updated_at=server.updated_at,
        )


__all__ = ["Database", "MCPRegistryRepository", "ServerNotFoundError", "ServerAlreadyExistsError"]
