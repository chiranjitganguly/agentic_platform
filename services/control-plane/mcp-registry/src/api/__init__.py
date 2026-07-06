"""API routes for the MCP Registry.

Endpoints map directly onto CLAUDE.md's "Adding a New MCP Server"
workflow: register a server (with its tools), discover it by ID/name,
search tools/servers, and publish new versions.
"""

from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from platform_sdk import get_logger, tracer

from src.database import (
    Database,
    MCPRegistryRepository,
    ServerAlreadyExistsError,
    ServerNotFoundError,
)
from src.schemas import (
    HealthUpdateRequest,
    PublishVersionRequest,
    RegisterServerRequest,
    SearchServersResponse,
    SearchToolsResponse,
    ServerResponse,
    UpdateServerRequest,
    VersionHistoryResponse,
)

logger = get_logger(__name__)

servers_router = APIRouter(prefix="/servers", tags=["servers"])
discovery_router = APIRouter(prefix="/discover", tags=["discovery"])
search_router = APIRouter(prefix="/search", tags=["search"])


async def get_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a database session scoped to this request.

    Must be used via `Depends(get_session)`, not called/awaited
    directly and not drained manually with `async for ... : return`.
    FastAPI enters and closes async-generator dependencies itself, in
    the same task as the request handler, which is what keeps the
    underlying `async with session_maker() as session: ... finally:
    await session.close()` block in Database.get_session() consistent.

    An earlier version of this dependency called
    `database.get_session()` and did `async for session in ...: return
    session`, extracting the session and discarding the generator.
    That triggers the generator's `finally: await session.close()` via
    GeneratorExit as soon as the enclosing coroutine returns -- often
    while the very session just handed back was still being used
    higher up the stack -- and surfaced under real load (not on the
    happy path) as:
        sqlalchemy.exc.IllegalStateChangeError: Method 'close()' can't
        be called here; method '_connection_for_bind()' is already in
        progress...
    Confirmed by reproduction (two sequential requests: the second
    would intermittently hit this) before switching to the pattern below.

    Also not used: a bare `Depends(Database)` (the pattern
    services/control-plane/agent-registry uses), which calls `Database()`
    with no arguments and crashes since Database.__init__ requires
    settings -- also confirmed by reproduction.
    """
    database: Database = request.app.state.database
    async for session in database.get_session():
        yield session


@servers_router.post("", response_model=ServerResponse, status_code=status.HTTP_201_CREATED)
async def register_server(
    request: RegisterServerRequest,
    session: AsyncSession = Depends(get_session),
) -> ServerResponse:
    """Register a new MCP server along with its initial version and tool catalog."""
    with tracer.start_as_current_span("register_server"):
        logger.info("registering_server", name=request.name, owner_id=request.owner_id)

        repo = MCPRegistryRepository(session)

        try:
            server = await repo.register_server(request)
        except ServerAlreadyExistsError as e:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e

        logger.info("server_registered", server_id=server.id)
        return server


@discovery_router.get("/{server_id}", response_model=ServerResponse)
async def discover_server(server_id: str, session: AsyncSession = Depends(get_session)) -> ServerResponse:
    """Discover a registered MCP server by ID."""
    with tracer.start_as_current_span("discover_server"):
        repo = MCPRegistryRepository(session)

        server = await repo.get_server(server_id)
        if server is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Server not found: {server_id}")
        return server


@discovery_router.get("/by-name/{name}", response_model=ServerResponse)
async def discover_server_by_name(name: str, session: AsyncSession = Depends(get_session)) -> ServerResponse:
    """Discover a registered MCP server by its unique name."""
    with tracer.start_as_current_span("discover_server_by_name"):
        repo = MCPRegistryRepository(session)

        server = await repo.get_server_by_name(name)
        if server is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Server not found: {name}")
        return server


@search_router.get("/servers", response_model=SearchServersResponse)
async def search_servers(
    query: str | None = None,
    # `list[str] | None = None` silently fails to parse repeated
    # ?tags=a&tags=b query params in this FastAPI version -- it always
    # returns None regardless of what's sent (confirmed by reproduction
    # with a minimal isolated FastAPI app, during artifact-service
    # development). Query(default=None) parses correctly.
    tags: list[str] | None = Query(default=None),
    owner_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
) -> SearchServersResponse:
    """Search registered MCP servers by name/description, tags, or owner."""
    with tracer.start_as_current_span("search_servers"):
        repo = MCPRegistryRepository(session)

        servers, total = await repo.search_servers(
            query=query,
            tags=tags,
            owner_id=owner_id,
            limit=limit,
            offset=offset,
        )
        return SearchServersResponse(total=total, limit=limit, offset=offset, servers=servers)


@search_router.get("/tools", response_model=SearchToolsResponse)
async def search_tools(
    query: str | None = None,
    server_id: str | None = None,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
) -> SearchToolsResponse:
    """Search tools across all registered servers' current versions."""
    with tracer.start_as_current_span("search_tools"):
        repo = MCPRegistryRepository(session)

        tools, total = await repo.search_tools(
            query=query,
            server_id=server_id,
            limit=limit,
            offset=offset,
        )
        return SearchToolsResponse(total=total, limit=limit, offset=offset, tools=tools)


@servers_router.patch("/{server_id}", response_model=ServerResponse)
async def update_server(
    server_id: str,
    request: UpdateServerRequest,
    session: AsyncSession = Depends(get_session),
) -> ServerResponse:
    """Update mutable metadata for a registered server."""
    with tracer.start_as_current_span("update_server"):
        repo = MCPRegistryRepository(session)

        server = await repo.update_server(server_id, request)
        if server is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Server not found: {server_id}")
        return server


@servers_router.post("/{server_id}/versions", response_model=ServerResponse, status_code=status.HTTP_201_CREATED)
async def publish_version(
    server_id: str,
    request: PublishVersionRequest,
    session: AsyncSession = Depends(get_session),
) -> ServerResponse:
    """Publish a new version of a server, replacing its tool catalog."""
    with tracer.start_as_current_span("publish_version"):
        repo = MCPRegistryRepository(session)

        try:
            server = await repo.publish_version(server_id, request)
        except ServerNotFoundError as e:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e)) from e

        logger.info("version_published", server_id=server_id, version=request.version)
        return server


@servers_router.get("/{server_id}/versions", response_model=VersionHistoryResponse)
async def get_version_history(
    server_id: str,
    session: AsyncSession = Depends(get_session),
) -> VersionHistoryResponse:
    """Get the full version history for a server, newest first."""
    with tracer.start_as_current_span("get_version_history"):
        repo = MCPRegistryRepository(session)

        versions = await repo.get_version_history(server_id)
        if versions is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Server not found: {server_id}")
        return VersionHistoryResponse(server_id=server_id, versions=versions)


@servers_router.post("/{server_id}/health", status_code=status.HTTP_204_NO_CONTENT)
async def update_health(
    server_id: str,
    request: HealthUpdateRequest,
    session: AsyncSession = Depends(get_session),
) -> None:
    """Update a server's health status (typically called by a monitoring process)."""
    with tracer.start_as_current_span("update_health"):
        repo = MCPRegistryRepository(session)

        updated = await repo.update_health(server_id, request)
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Server not found: {server_id}")


@servers_router.delete("/{server_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_server(server_id: str, session: AsyncSession = Depends(get_session)) -> None:
    """Delete a registered server and all of its versions and tools."""
    with tracer.start_as_current_span("delete_server"):
        repo = MCPRegistryRepository(session)

        deleted = await repo.delete_server(server_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Server not found: {server_id}")


# Wrapped in /api/v1 to match services/control-plane/agent-registry's
# convention, which the API Gateway's ServiceRoute.prefix config
# assumes (it forwards the full incoming path onto base_url + prefix).
router = APIRouter(prefix="/api/v1")
router.include_router(servers_router)
router.include_router(discovery_router)
router.include_router(search_router)

__all__ = ["router", "servers_router", "discovery_router", "search_router"]
