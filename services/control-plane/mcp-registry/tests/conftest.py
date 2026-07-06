"""Shared pytest fixtures for MCP Registry tests.

Tests run against a real Postgres instance rather than mocks or a
different dialect (e.g. SQLite): the models use
sqlalchemy.dialects.postgresql.ARRAY/UUID and a GIN index, none of
which exist outside Postgres, so testing against another engine would
exercise different code than what actually runs in production.

Set TEST_DATABASE_URL to point at a scratch Postgres instance, e.g.:
    docker run -d --name mcp-registry-test-pg -p 5433:5432 \\
      -e POSTGRES_USER=agent_user -e POSTGRES_PASSWORD=dev-password \\
      -e POSTGRES_DB=agent_platform postgres:16-alpine

    TEST_DATABASE_URL=postgresql://agent_user:dev-password@localhost:5433/agent_platform \\
      pytest tests/
"""

import os

import pytest_asyncio
from sqlalchemy import text

from platform_sdk import Settings

from src.database import Database
from src.models import Base

DEFAULT_TEST_DATABASE_URL = "postgresql://agent_user:dev-password@localhost:5433/agent_platform"


@pytest_asyncio.fixture
async def database():
    """Provide an initialized Database, truncating registry tables after each test."""
    settings = Settings(database_url=os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL))
    db = Database(settings)
    await db.initialize()

    yield db

    async with db.engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(text(f'TRUNCATE TABLE "{table.name}" CASCADE'))

    await db.close()


@pytest_asyncio.fixture
async def session(database):
    """Provide a database session for a single test."""
    async for s in database.get_session():
        yield s
        break
