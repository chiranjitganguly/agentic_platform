"""Shared pytest fixtures for Artifact Service tests.

Tests run against real Postgres and MinIO instances, not mocks --
signed URLs, object stat/metadata, and batch delete are exactly the
behaviors that differ between a real S3-compatible store and any mock,
so testing against one would validate different code than what runs in
production.

Set TEST_DATABASE_URL / TEST_MINIO_* to point at scratch instances, e.g.:
    docker run -d --name artifact-test-pg -p 5437:5432 \\
      -e POSTGRES_USER=agent_user -e POSTGRES_PASSWORD=dev-password \\
      -e POSTGRES_DB=agent_platform postgres:16-alpine
    docker run -d --name artifact-test-minio -p 9004:9000 -p 9005:9001 \\
      -e MINIO_ROOT_USER=minioadmin -e MINIO_ROOT_PASSWORD=dev-password \\
      minio/minio:RELEASE.2025-09-07T16-13-09Z server /data --console-address ":9001"

    TEST_DATABASE_URL=postgresql://agent_user:dev-password@localhost:5437/agent_platform \\
    TEST_MINIO_ENDPOINT=localhost:9004 \\
      pytest tests/
"""

import os

import pytest_asyncio
from sqlalchemy import text

from platform_sdk import MinIOClient, PostgreSQLPool, Settings

from src.database import ArtifactCatalog, initialize_schema
from src.models import Base

DEFAULT_TEST_DATABASE_URL = "postgresql://agent_user:dev-password@localhost:5437/agent_platform"
DEFAULT_TEST_MINIO_ENDPOINT = "localhost:9004"


def _test_settings() -> Settings:
    return Settings(
        database_url=os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL),
        minio_endpoint=os.getenv("TEST_MINIO_ENDPOINT", DEFAULT_TEST_MINIO_ENDPOINT),
        minio_access_key=os.getenv("TEST_MINIO_ACCESS_KEY", "minioadmin"),
        minio_secret_key=os.getenv("TEST_MINIO_SECRET_KEY", "dev-password"),
        minio_bucket=os.getenv("TEST_MINIO_BUCKET", "test-artifacts"),
        minio_secure=False,
    )


@pytest_asyncio.fixture
async def postgres_pool():
    """Provide an initialized PostgreSQLPool with the artifact schema, truncating tables after each test."""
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
async def catalog(db_session):
    """Provide an ArtifactCatalog bound to a fresh session."""
    return ArtifactCatalog(db_session)


@pytest_asyncio.fixture
async def minio_client():
    """Provide an initialized MinIOClient, clearing the test bucket after each test."""
    client = MinIOClient(_test_settings())
    await client.initialize()

    yield client

    object_names = await client.list_objects()
    if object_names:
        await client.delete_files(object_names)
