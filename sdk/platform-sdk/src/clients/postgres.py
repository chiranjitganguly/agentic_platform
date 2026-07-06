"""PostgreSQL connection pool management."""

from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class PostgreSQLPool:
    """PostgreSQL connection pool manager for async operations."""

    def __init__(self, settings: Settings):
        """Initialize PostgreSQL pool.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.engine = None
        self.async_session_maker = None

    async def initialize(self) -> None:
        """Initialize async engine and session factory."""
        # Convert postgresql:// to postgresql+asyncpg:// for async
        async_url = self.settings.database_url.replace(
            "postgresql://", "postgresql+asyncpg://"
        )

        self.engine = create_async_engine(
            async_url,
            pool_size=self.settings.database_pool_size,
            max_overflow=self.settings.database_max_overflow,
            echo=self.settings.database_echo,
            pool_pre_ping=self.settings.database_pool_pre_ping,
        )

        self.async_session_maker = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

        logger.info(
            "PostgreSQL pool initialized",
            pool_size=self.settings.database_pool_size,
        )

    async def close(self) -> None:
        """Close database connections."""
        if self.engine:
            await self.engine.dispose()
            logger.info("PostgreSQL pool closed")

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get async database session.

        Yields:
            AsyncSession for database operations
        """
        if not self.async_session_maker:
            raise RuntimeError("PostgreSQL pool not initialized")

        async with self.async_session_maker() as session:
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
            True if database is accessible, False otherwise
        """
        try:
            if not self.engine:
                return False

            async with self.engine.begin() as conn:
                # SQLAlchemy 2.0 rejects raw strings passed to execute()
                # with "Not an executable object: 'SELECT 1'" -- confirmed
                # by reproduction against a real Postgres instance. Every
                # call here previously raised internally and was silently
                # swallowed by the except below, so this always reported
                # unhealthy regardless of actual connectivity.
                await conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error("PostgreSQL health check failed", error=str(e))
            return False
