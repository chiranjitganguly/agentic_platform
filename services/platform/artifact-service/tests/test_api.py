"""End-to-end API tests for the Artifact Service, run against a real app instance with real Postgres+MinIO.

Exercises the full request path through FastAPI's routing and query
parameter parsing -- not just the repository layer directly -- since a
real bug (list-typed query params silently returning None under
`Optional[list[str]] = None`) was only caught by testing the actual
HTTP layer, not the repository in isolation.
"""

import os

import httpx
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient

from tests.conftest import _test_settings


@pytest_asyncio.fixture
async def app_client(postgres_pool, minio_client):
    """Provide a TestClient for the real FastAPI app, wired to the same test Postgres+MinIO as other fixtures.

    Reuses postgres_pool/minio_client's already-initialized schema/bucket
    and cleanup rather than letting the app's own lifespan create a
    second, separate pool -- this keeps the app under test talking to
    the exact same database state the test asserts against afterward.
    """
    settings = _test_settings()
    os.environ["DATABASE_URL"] = settings.database_url
    os.environ["MINIO_ENDPOINT"] = settings.minio_endpoint
    os.environ["MINIO_ACCESS_KEY"] = settings.minio_access_key
    os.environ["MINIO_SECRET_KEY"] = settings.minio_secret_key
    os.environ["MINIO_BUCKET"] = settings.minio_bucket
    os.environ["MINIO_SECURE"] = "false"

    from src.main import app

    with TestClient(app) as client:
        yield client


@pytest.mark.asyncio
async def test_health_endpoints(app_client):
    r = app_client.get("/health/live")
    assert r.status_code == 200

    r = app_client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["checks"]["postgres"] is True
    assert r.json()["checks"]["minio"] is True


@pytest.mark.asyncio
async def test_upload_download_and_delete_lifecycle(app_client):
    content = b"end-to-end lifecycle test content"
    r = app_client.post(
        "/artifacts",
        files={"file": ("lifecycle.txt", content, "text/plain")},
        data={"category": "test", "tags": "a,b"},
    )
    assert r.status_code == 201
    artifact = r.json()
    assert artifact["size_bytes"] == len(content)
    assert artifact["tags"] == ["a", "b"]

    r = app_client.get(f"/artifacts/{artifact['id']}/download")
    assert r.status_code == 200
    assert r.content == content

    r = app_client.delete(f"/artifacts/{artifact['id']}")
    assert r.status_code == 204

    r = app_client.get(f"/artifacts/{artifact['id']}")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_presigned_upload_then_register_flow(app_client):
    r = app_client.post("/artifacts/upload-url", json={"filename": "direct.bin", "expires_in_seconds": 120})
    assert r.status_code == 200
    upload_url = r.json()["url"]
    object_key = r.json()["object_key"]

    put_resp = httpx.put(upload_url, content=b"direct bytes")
    assert put_resp.status_code == 200

    r = app_client.post("/artifacts/register", json={"object_key": object_key, "filename": "direct.bin"})
    assert r.status_code == 201
    assert r.json()["size_bytes"] == len(b"direct bytes")


@pytest.mark.asyncio
async def test_register_nonexistent_object_returns_404(app_client):
    r = app_client.post("/artifacts/register", json={"object_key": "never-uploaded.bin", "filename": "x"})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_list_artifacts_filters_by_single_tag(app_client):
    """Regression test: `Optional[list[str]] = None` silently dropped repeated
    ?tags=... query params (always parsed as None), confirmed by reproduction
    with a minimal isolated FastAPI app. Fixed with Query(default=None)."""
    app_client.post(
        "/artifacts",
        files={"file": ("tagged.txt", b"x", "text/plain")},
        data={"tags": "reviewed"},
    )
    app_client.post(
        "/artifacts",
        files={"file": ("untagged.txt", b"y", "text/plain")},
        data={"tags": "draft"},
    )

    r = app_client.get("/artifacts", params={"tags": ["reviewed"]})
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["artifacts"][0]["filename"] == "tagged.txt"


@pytest.mark.asyncio
async def test_list_artifacts_with_no_tags_filter_returns_all(app_client):
    app_client.post("/artifacts", files={"file": ("f1.txt", b"x", "text/plain")})
    app_client.post("/artifacts", files={"file": ("f2.txt", b"y", "text/plain")})

    r = app_client.get("/artifacts")
    assert r.status_code == 200
    assert r.json()["total"] == 2


@pytest.mark.asyncio
async def test_update_and_search_artifact(app_client):
    r = app_client.post("/artifacts", files={"file": ("upd.txt", b"x", "text/plain")})
    artifact_id = r.json()["id"]

    r = app_client.patch(f"/artifacts/{artifact_id}", json={"description": "now described"})
    assert r.status_code == 200
    assert r.json()["description"] == "now described"

    r = app_client.get("/artifacts", params={"query": "upd"})
    assert r.json()["total"] == 1


@pytest.mark.asyncio
async def test_get_download_url_for_nonexistent_artifact_404s(app_client):
    r = app_client.get("/artifacts/00000000-0000-0000-0000-000000000000/download-url")
    assert r.status_code == 404
