"""Shared pytest fixtures for Memory Service tests.

Tests run against real Postgres (with pgvector) and Redis instances,
not mocks or alternate dialects/backends -- the models use
pgvector.sqlalchemy.Vector and cosine_distance queries that don't exist
outside Postgres+pgvector, and the short-term store's behavior (list
trimming, TTL refresh) is exactly what makes Redis the right tool here,
so mocking it would test different code than what runs in production.

Set TEST_DATABASE_URL / TEST_REDIS_URL to point at scratch instances, e.g.:
    docker run -d --name memory-test-pg -p 5436:5432 \\
      -e POSTGRES_USER=agent_user -e POSTGRES_PASSWORD=dev-password \\
      -e POSTGRES_DB=agent_platform pgvector/pgvector:pg16
    docker run -d --name memory-test-redis -p 6380:6379 redis:7-alpine

    TEST_DATABASE_URL=postgresql://agent_user:dev-password@localhost:5436/agent_platform \\
    TEST_REDIS_URL=redis://localhost:6380 \\
      pytest tests/
"""

import os

import pytest_asyncio
from sqlalchemy import text

from platform_sdk import RedisClient, Settings

from src.database import initialize_schema
from src.database.postgres_store import LongTermMemoryStore, SessionStore
from src.database.redis_store import SessionMessageStore, ShortTermMemoryStore
from src.models import Base

DEFAULT_TEST_DATABASE_URL = "postgresql://agent_user:dev-password@localhost:5436/agent_platform"
DEFAULT_TEST_REDIS_URL = "redis://localhost:6380"


def _test_settings() -> Settings:
    return Settings(
        database_url=os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL),
        redis_url=os.getenv("TEST_REDIS_URL", DEFAULT_TEST_REDIS_URL),
    )


@pytest_asyncio.fixture
async def postgres_pool():
    """Provide an initialized PostgreSQLPool with the memory schema, truncating tables after each test."""
    from platform_sdk import PostgreSQLPool

    pool = PostgreSQLPool(_test_settings())
    await pool.initialize()
    await initialize_schema(pool)

    yield pool

    async with pool.engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))

    await pool.close()


@pytest_asyncio.fixture
async def db_session(postgres_pool):
    """Provide a database session for a single test."""
    async for session in postgres_pool.get_session():
        yield session
        break


@pytest_asyncio.fixture
async def long_term_store(db_session):
    """Provide a LongTermMemoryStore bound to a fresh session."""
    return LongTermMemoryStore(db_session)


@pytest_asyncio.fixture
async def session_store(db_session):
    """Provide a SessionStore bound to a fresh session."""
    return SessionStore(db_session)


@pytest_asyncio.fixture
async def redis_client():
    """Provide an initialized RedisClient, flushing test keys after each test."""
    client = RedisClient(_test_settings())
    await client.initialize()

    yield client

    # Only clear this service's own key namespaces, not the whole
    # Redis instance, in case it's ever pointed at something shared.
    keys = await client.client.keys("memory:*")
    if keys:
        await client.client.delete(*keys)

    await client.close()


@pytest_asyncio.fixture
async def short_term_store(redis_client):
    """Provide a ShortTermMemoryStore with short test-friendly defaults."""
    return ShortTermMemoryStore(redis_client, default_ttl_seconds=60, default_max_items=5)


@pytest_asyncio.fixture
async def session_message_store(redis_client):
    """Provide a SessionMessageStore with test-friendly defaults."""
    return SessionMessageStore(redis_client, default_ttl_seconds=60, default_max_items=200)
