"""HTTP API tests for the MCP Registry, run against a real Postgres instance.

Each test gets its own TestClient (a fresh app lifespan), but
test_sequential_requests_do_not_corrupt_session_lifecycle still issues
multiple requests through that single client/app instance -- that's
the scenario that surfaced the original get_session() bug (see the
docstring on src/api/get_session), which only appeared on the second
of two sequential requests, not on a single isolated request.
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "postgresql://agent_user:dev-password@localhost:5433/agent_platform")
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)

from src.main import app  # noqa: E402 - must follow the DATABASE_URL default above
from src.models import Base  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

    # Truncate using a plain synchronous psycopg connection, not the
    # app's own asyncpg engine: TestClient's context manager runs its
    # own event loop internally, and reusing/re-entering asyncio from
    # outside that loop after the `with` block exits raises
    # "Task ... got Future ... attached to a different loop" (confirmed
    # by reproduction with an `asyncio.run()`-based truncate here
    # instead). A separate sync connection sidesteps event-loop
    # ownership entirely. Each test uses distinct server names, but
    # this keeps test order/failures from leaking state between tests
    # via the shared Postgres instance.
    with psycopg.connect(TEST_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")) as conn:
        with conn.cursor() as cur:
            for table in reversed(Base.metadata.sorted_tables):
                cur.execute(f'TRUNCATE TABLE "{table.name}" CASCADE')
        conn.commit()


def _register_payload(name: str = "http-api-echo-tools", **overrides) -> dict:
    payload = {
        "name": name,
        "version": "1.0.0",
        "description": "Echo tools via HTTP API test",
        "endpoint_url": "http://echo-tools-mcp-server:8000/mcp",
        "owner_id": "user-1",
        "owner_name": "Alice",
        "owner_email": "alice@example.com",
        "tags": ["sample"],
        "tools": [{"name": "echo", "description": "Echo text", "input_schema": {"type": "object"}}],
    }
    payload.update(overrides)
    return payload


def test_health_endpoints(client):
    assert client.get("/health/live").status_code == 200

    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["checks"]["database"] is True


def test_register_and_discover_server(client):
    r = client.post("/servers", json=_register_payload("register-discover-test"))
    assert r.status_code == 201
    server = r.json()
    assert server["tool_count"] == 1

    by_id = client.get(f"/discover/{server['id']}")
    assert by_id.status_code == 200
    assert by_id.json()["name"] == "register-discover-test"

    by_name = client.get("/discover/by-name/register-discover-test")
    assert by_name.status_code == 200
    assert by_name.json()["id"] == server["id"]


def test_discover_unknown_server_returns_404(client):
    r = client.get("/discover/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


def test_sequential_requests_do_not_corrupt_session_lifecycle(client):
    """Regression test for the get_session() IllegalStateChangeError bug.

    The original buggy dependency (`async for session in
    database.get_session(): return session`) worked on a single
    isolated request but corrupted session state on a *subsequent*
    request against the same running app, raising
    sqlalchemy.exc.IllegalStateChangeError. A single request is not
    enough to catch this -- it requires at least two sequential
    requests through the same TestClient/app instance, which is what
    this test does.
    """
    r1 = client.post("/servers", json=_register_payload("sequential-a"))
    assert r1.status_code == 201

    # This second request is what triggered the bug; asserting 409 (not
    # a 500) proves both requests completed cleanly through the same
    # session-dependency lifecycle.
    r2 = client.post("/servers", json=_register_payload("sequential-a"))
    assert r2.status_code == 409

    r3 = client.post("/servers", json=_register_payload("sequential-b"))
    assert r3.status_code == 201


def test_search_servers_and_tools(client):
    client.post("/servers", json=_register_payload("search-test-server"))

    servers_resp = client.get("/search/servers", params={"query": "search-test"})
    assert servers_resp.status_code == 200
    assert servers_resp.json()["total"] == 1

    tools_resp = client.get("/search/tools", params={"query": "echo"})
    assert tools_resp.status_code == 200
    tool_ids = [t["tool_id"] for t in tools_resp.json()["tools"]]
    assert "search-test-server.echo" in tool_ids


def test_publish_version_and_history(client):
    r = client.post("/servers", json=_register_payload("versioned-server"))
    server_id = r.json()["id"]

    publish = client.post(
        f"/servers/{server_id}/versions",
        json={"version": "2.0.0", "changelog": "v2", "tools": [{"name": "echo2", "input_schema": {}}]},
    )
    assert publish.status_code == 201
    assert publish.json()["current_version"]["version"] == "2.0.0"

    history = client.get(f"/servers/{server_id}/versions")
    assert history.status_code == 200
    versions = [v["version"] for v in history.json()["versions"]]
    assert versions == ["2.0.0", "1.0.0"]


def test_update_metadata_and_health(client):
    r = client.post("/servers", json=_register_payload("update-test-server"))
    server_id = r.json()["id"]

    patch = client.patch(f"/servers/{server_id}", json={"description": "patched"})
    assert patch.status_code == 200
    assert patch.json()["description"] == "patched"

    health = client.post(f"/servers/{server_id}/health", json={"status": "healthy", "message": "ok"})
    assert health.status_code == 204

    refreshed = client.get(f"/discover/{server_id}")
    assert refreshed.json()["health"]["status"] == "healthy"


def test_delete_server(client):
    r = client.post("/servers", json=_register_payload("delete-test-server"))
    server_id = r.json()["id"]

    delete = client.delete(f"/servers/{server_id}")
    assert delete.status_code == 204

    gone = client.get(f"/discover/{server_id}")
    assert gone.status_code == 404

    delete_again = client.delete(f"/servers/{server_id}")
    assert delete_again.status_code == 404
