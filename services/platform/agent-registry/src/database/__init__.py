"""Database access for Agent Registry."""

from typing import AsyncGenerator, Optional
import uuid

from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import selectinload

from platform_sdk import Settings, get_logger

from src.models import Agent, AgentVersion, Base
from src.schemas import (
    RegisterAgentRequest,
    AgentResponse,
    AgentVersionSchema,
    HealthStatusSchema,
    AgentOwnershipSchema,
    PublishVersionRequest,
)

logger = get_logger(__name__)


class Database:
    """Database connection manager."""

    def __init__(self, settings: Settings):
        """Initialize database.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.engine = None
        self.session_maker = None

    async def initialize(self) -> None:
        """Initialize database connection and create tables."""
        async_url = self.settings.database_url.replace(
            "postgresql://", "postgresql+asyncpg://"
        )

        self.engine = create_async_engine(
            async_url,
            pool_size=10,
            max_overflow=5,
            echo=False,
        )

        self.session_maker = async_sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)

        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        logger.info("database_initialized")

    async def close(self) -> None:
        """Close database connections."""
        if self.engine:
            await self.engine.dispose()
            logger.info("database_closed")

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get database session.

        Yields:
            AsyncSession for database operations
        """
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
            True if database is accessible
        """
        try:
            async with self.session_maker() as session:
                await session.execute(select(1))
            return True
        except Exception as e:
            logger.error("database_health_check_failed", error=str(e))
            return False


class AgentRepository:
    """Repository for agent operations."""

    def __init__(self, session: AsyncSession):
        """Initialize repository.

        Args:
            session: Database session
        """
        self.session = session

    async def register_agent(self, request: RegisterAgentRequest) -> AgentResponse:
        """Register new agent.

        Args:
            request: Registration request

        Returns:
            Registered agent response
        """
        agent = Agent(
            id=uuid.uuid4(),
            name=request.name,
            description=request.description,
            current_version=request.version,
            owner_id=request.owner_id,
            owner_name=request.owner_name,
            owner_email=request.owner_email,
            team=request.team,
            capabilities=request.capabilities,
            tags=request.tags,
            metadata=request.metadata,
            health_status="healthy",
            uptime_percentage=100.0,
        )

        self.session.add(agent)
        await self.session.flush()

        # Create initial version
        version = AgentVersion(
            agent_id=agent.id,
            version=request.version,
            is_stable=True,
        )
        self.session.add(version)
        await self.session.commit()

        logger.info("agent_registered", agent_id=str(agent.id), name=request.name)

        return self._to_agent_response(agent, version)

    async def get_agent(self, agent_id: str) -> Optional[AgentResponse]:
        """Get agent by ID.

        Args:
            agent_id: Agent ID

        Returns:
            Agent response or None
        """
        try:
            agent_uuid = uuid.UUID(agent_id)
        except ValueError:
            return None

        stmt = select(Agent).where(Agent.id == agent_uuid)
        result = await self.session.execute(stmt)
        agent = result.scalar_one_or_none()

        if not agent:
            return None

        # Get current version
        version_stmt = select(AgentVersion).where(
            and_(
                AgentVersion.agent_id == agent.id,
                AgentVersion.version == agent.current_version,
            )
        )
        version_result = await self.session.execute(version_stmt)
        version = version_result.scalar_one()

        return self._to_agent_response(agent, version)

    async def get_agent_by_name(self, name: str) -> Optional[AgentResponse]:
        """Get agent by name.

        Args:
            name: Agent name

        Returns:
            Agent response or None
        """
        stmt = select(Agent).where(Agent.name == name)
        result = await self.session.execute(stmt)
        agent = result.scalar_one_or_none()

        if not agent:
            return None

        version_stmt = select(AgentVersion).where(
            and_(
                AgentVersion.agent_id == agent.id,
                AgentVersion.version == agent.current_version,
            )
        )
        version_result = await self.session.execute(version_stmt)
        version = version_result.scalar_one()

        return self._to_agent_response(agent, version)

    async def search_agents(
        self,
        query: Optional[str] = None,
        tags: Optional[list[str]] = None,
        capabilities: Optional[list[str]] = None,
        owner_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AgentResponse], int]:
        """Search agents.

        Args:
            query: Search query
            tags: Filter by tags
            capabilities: Filter by capabilities
            owner_id: Filter by owner
            limit: Result limit
            offset: Result offset

        Returns:
            Tuple of (agents, total_count)
        """
        conditions = []

        if query:
            conditions.append(
                or_(
                    Agent.name.ilike(f"%{query}%"),
                    Agent.description.ilike(f"%{query}%"),
                )
            )

        if owner_id:
            conditions.append(Agent.owner_id == owner_id)

        if tags:
            for tag in tags:
                conditions.append(Agent.tags.contains([tag]))

        if capabilities:
            for cap in capabilities:
                conditions.append(Agent.capabilities.contains([cap]))

        # Count total
        count_stmt = select(Agent)
        if conditions:
            count_stmt = count_stmt.where(and_(*conditions))
        count_result = await self.session.execute(select(Agent).where(and_(*conditions) if conditions else True))
        total = len(count_result.fetchall())

        # Get paginated results
        stmt = select(Agent)
        if conditions:
            stmt = stmt.where(and_(*conditions))
        stmt = stmt.order_by(Agent.created_at.desc()).limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        agents = result.scalars().all()

        responses = []
        for agent in agents:
            version_stmt = select(AgentVersion).where(
                and_(
                    AgentVersion.agent_id == agent.id,
                    AgentVersion.version == agent.current_version,
                )
            )
            version_result = await self.session.execute(version_stmt)
            version = version_result.scalar_one()
            responses.append(self._to_agent_response(agent, version))

        return responses, total

    async def publish_version(self, agent_id: str, request: PublishVersionRequest) -> AgentResponse:
        """Publish new agent version.

        Args:
            agent_id: Agent ID
            request: Publish request

        Returns:
            Updated agent response
        """
        try:
            agent_uuid = uuid.UUID(agent_id)
        except ValueError:
            raise ValueError("Invalid agent ID")

        # Get agent
        stmt = select(Agent).where(Agent.id == agent_uuid)
        result = await self.session.execute(stmt)
        agent = result.scalar_one_or_none()

        if not agent:
            raise ValueError("Agent not found")

        # Create new version
        version = AgentVersion(
            agent_id=agent.id,
            version=request.version,
            is_stable=request.is_stable,
            changelog=request.changelog,
        )
        self.session.add(version)

        # Update agent current version
        agent.current_version = request.version
        agent.updated_at = __import__("datetime").datetime.utcnow()

        await self.session.commit()

        logger.info("version_published", agent_id=agent_id, version=request.version)

        return self._to_agent_response(agent, version)

    async def update_agent(self, agent_id: str, **kwargs) -> Optional[AgentResponse]:
        """Update agent metadata.

        Args:
            agent_id: Agent ID
            **kwargs: Fields to update

        Returns:
            Updated agent response or None
        """
        try:
            agent_uuid = uuid.UUID(agent_id)
        except ValueError:
            return None

        stmt = select(Agent).where(Agent.id == agent_uuid)
        result = await self.session.execute(stmt)
        agent = result.scalar_one_or_none()

        if not agent:
            return None

        for key, value in kwargs.items():
            if value is not None and hasattr(agent, key):
                setattr(agent, key, value)

        agent.updated_at = __import__("datetime").datetime.utcnow()
        await self.session.commit()

        logger.info("agent_updated", agent_id=agent_id)

        version_stmt = select(AgentVersion).where(
            and_(
                AgentVersion.agent_id == agent.id,
                AgentVersion.version == agent.current_version,
            )
        )
        version_result = await self.session.execute(version_stmt)
        version = version_result.scalar_one()

        return self._to_agent_response(agent, version)

    async def update_health_status(
        self, agent_id: str, status: str, uptime: float, message: Optional[str] = None
    ) -> bool:
        """Update agent health status.

        Args:
            agent_id: Agent ID
            status: Health status
            uptime: Uptime percentage
            message: Status message

        Returns:
            True if updated
        """
        try:
            agent_uuid = uuid.UUID(agent_id)
        except ValueError:
            return False

        stmt = select(Agent).where(Agent.id == agent_uuid)
        result = await self.session.execute(stmt)
        agent = result.scalar_one_or_none()

        if not agent:
            return False

        agent.health_status = status
        agent.uptime_percentage = uptime
        agent.health_message = message
        agent.health_checked_at = __import__("datetime").datetime.utcnow()

        await self.session.commit()
        return True

    def _to_agent_response(self, agent: Agent, version: AgentVersion) -> AgentResponse:
        """Convert agent to response.

        Args:
            agent: Agent model
            version: Agent version

        Returns:
            Agent response
        """
        return AgentResponse(
            id=str(agent.id),
            name=agent.name,
            description=agent.description,
            current_version=AgentVersionSchema(
                version=version.version,
                released_at=version.released_at,
                is_stable=version.is_stable,
                changelog=version.changelog,
            ),
            ownership=AgentOwnershipSchema(
                owner_id=agent.owner_id,
                owner_name=agent.owner_name,
                owner_email=agent.owner_email,
                team=agent.team,
            ),
            health_status=HealthStatusSchema(
                status=agent.health_status,
                last_checked_at=agent.health_checked_at or agent.created_at,
                uptime_percentage=agent.uptime_percentage,
                message=agent.health_message,
            ),
            capabilities=agent.capabilities,
            tags=agent.tags,
            metadata=agent.metadata,
            created_at=agent.created_at,
            updated_at=agent.updated_at,
        )


__all__ = ["Database", "AgentRepository"]
