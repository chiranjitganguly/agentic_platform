"""API routes for Agent Registry."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from platform_sdk import get_logger, tracer

from src.database import AgentRepository
from src.schemas import (
    RegisterAgentRequest,
    AgentResponse,
    UpdateAgentRequest,
    PublishVersionRequest,
    SearchAgentsRequest,
    SearchResultsResponse,
)

logger = get_logger(__name__)

# Create routers
agents_router = APIRouter(prefix="/agents", tags=["agents"])
discovery_router = APIRouter(prefix="/discover", tags=["discovery"])
search_router = APIRouter(prefix="/search", tags=["search"])


# Dependencies
async def get_db_session(request: Request) -> AsyncSession:
    """Get a database session scoped to this request.

    Reads the app-level `Database` instance from `request.app.state`
    (set in main.py's startup handler) and delegates to its own
    `get_session()` async generator, which already wraps the session in
    `async with` and closes it in `finally`.

    The previous version used a bare `Depends(Database)` (no callable
    passed to Depends, so FastAPI tried to construct a `Database` itself
    by introspecting `Database.__init__(self, settings: Settings)` --
    since `Settings` is a Pydantic model, FastAPI treated `settings` as
    an expected request body field, breaking every endpoint on this
    router with a 422 demanding `settings`/`request` body fields that
    don't belong to the actual request schema. Confirmed by reproduction;
    this meant no endpoint on this service had ever actually worked.
    """
    async for session in request.app.state.database.get_session():
        yield session


# Register Agent
@agents_router.post("", response_model=AgentResponse, status_code=status.HTTP_201_CREATED)
async def register_agent(
    request: RegisterAgentRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    """Register a new agent.

    Args:
        request: Registration request
        session: Database session

    Returns:
        Registered agent
    """
    with tracer.start_as_current_span("register_agent"):
        logger.info("registering_agent", name=request.name, owner_id=request.owner_id)

        repo = AgentRepository(session)
        existing = await repo.get_agent_by_name(request.name)
        if existing:
            raise HTTPException(status_code=409, detail="Agent name already exists")

        agent = await repo.register_agent(request)
        logger.info("agent_registered", agent_id=agent.id)
        return agent


# Discover Agent
@discovery_router.get("/{agent_id}", response_model=AgentResponse)
async def discover_agent(
    agent_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    """Discover agent by ID.

    Args:
        agent_id: Agent ID
        session: Database session

    Returns:
        Agent details
    """
    with tracer.start_as_current_span("discover_agent"):
        logger.info("discovering_agent", agent_id=agent_id)

        repo = AgentRepository(session)
        agent = await repo.get_agent(agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        return agent


@discovery_router.get("/by-name/{agent_name}", response_model=AgentResponse)
async def discover_agent_by_name(
    agent_name: str,
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    """Discover agent by name.

    Args:
        agent_name: Agent name
        session: Database session

    Returns:
        Agent details
    """
    with tracer.start_as_current_span("discover_agent_by_name"):
        logger.info("discovering_agent_by_name", name=agent_name)

        repo = AgentRepository(session)
        agent = await repo.get_agent_by_name(agent_name)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        return agent


# Search Agents
@search_router.post("", response_model=SearchResultsResponse)
async def search_agents(
    request: SearchAgentsRequest,
    session: AsyncSession = Depends(get_db_session),
) -> SearchResultsResponse:
    """Search agents by query, tags, capabilities, or owner.

    Args:
        request: Search request
        session: Database session

    Returns:
        Search results
    """
    with tracer.start_as_current_span("search_agents"):
        logger.info(
            "searching_agents",
            query=request.query,
            tags=request.tags,
            capabilities=request.capabilities,
        )

        repo = AgentRepository(session)
        agents, total = await repo.search_agents(
            query=request.query,
            tags=request.tags,
            capabilities=request.capabilities,
            owner_id=request.owner_id,
            limit=request.limit,
            offset=request.offset,
        )

        logger.info("agents_found", total=total, returned=len(agents))
        return SearchResultsResponse(
            total=total,
            limit=request.limit,
            offset=request.offset,
            agents=agents,
        )


@search_router.get("/by-tag/{tag}", response_model=SearchResultsResponse)
async def search_by_tag(
    tag: str,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db_session),
) -> SearchResultsResponse:
    """Search agents by tag.

    Args:
        tag: Tag to search
        limit: Result limit
        offset: Result offset
        session: Database session

    Returns:
        Search results
    """
    with tracer.start_as_current_span("search_by_tag"):
        logger.info("searching_by_tag", tag=tag)

        repo = AgentRepository(session)
        agents, total = await repo.search_agents(tags=[tag], limit=limit, offset=offset)

        return SearchResultsResponse(
            total=total,
            limit=limit,
            offset=offset,
            agents=agents,
        )


@search_router.get("/by-capability/{capability}", response_model=SearchResultsResponse)
async def search_by_capability(
    capability: str,
    limit: int = 50,
    offset: int = 0,
    session: AsyncSession = Depends(get_db_session),
) -> SearchResultsResponse:
    """Search agents by capability.

    Args:
        capability: Capability to search
        limit: Result limit
        offset: Result offset
        session: Database session

    Returns:
        Search results
    """
    with tracer.start_as_current_span("search_by_capability"):
        logger.info("searching_by_capability", capability=capability)

        repo = AgentRepository(session)
        agents, total = await repo.search_agents(capabilities=[capability], limit=limit, offset=offset)

        return SearchResultsResponse(
            total=total,
            limit=limit,
            offset=offset,
            agents=agents,
        )


# Version Management
@agents_router.post("/{agent_id}/versions", response_model=AgentResponse)
async def publish_version(
    agent_id: str,
    request: PublishVersionRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    """Publish a new agent version.

    Args:
        agent_id: Agent ID
        request: Version publish request
        session: Database session

    Returns:
        Updated agent
    """
    with tracer.start_as_current_span("publish_version"):
        logger.info("publishing_version", agent_id=agent_id, version=request.version)

        repo = AgentRepository(session)
        try:
            agent = await repo.publish_version(agent_id, request)
            logger.info("version_published", agent_id=agent_id)
            return agent
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))


# Health Status
@agents_router.patch("/{agent_id}/health", response_model=AgentResponse)
async def update_health(
    agent_id: str,
    status: str,
    uptime: float,
    message: str | None = None,
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    """Update agent health status.

    Args:
        agent_id: Agent ID
        status: Health status
        uptime: Uptime percentage
        message: Status message
        session: Database session

    Returns:
        Updated agent
    """
    with tracer.start_as_current_span("update_health"):
        logger.info("updating_health", agent_id=agent_id, status=status, uptime=uptime)

        repo = AgentRepository(session)
        success = await repo.update_health_status(agent_id, status, uptime, message)
        if not success:
            raise HTTPException(status_code=404, detail="Agent not found")

        agent = await repo.get_agent(agent_id)
        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        return agent


# Update Agent Metadata
@agents_router.patch("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: str,
    request: UpdateAgentRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    """Update agent metadata.

    Args:
        agent_id: Agent ID
        request: Update request
        session: Database session

    Returns:
        Updated agent
    """
    with tracer.start_as_current_span("update_agent"):
        logger.info("updating_agent", agent_id=agent_id)

        repo = AgentRepository(session)
        agent = await repo.update_agent(
            agent_id,
            description=request.description,
            capabilities=request.capabilities,
            tags=request.tags,
            extra_metadata=request.extra_metadata,
        )

        if not agent:
            raise HTTPException(status_code=404, detail="Agent not found")

        logger.info("agent_updated", agent_id=agent_id)
        return agent


# Aggregate router
router = APIRouter(prefix="/api/v1")
router.include_router(agents_router)
router.include_router(discovery_router)
router.include_router(search_router)

__all__ = ["router", "agents_router", "discovery_router", "search_router"]
