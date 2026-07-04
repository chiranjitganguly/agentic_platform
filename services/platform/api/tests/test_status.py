"""Tests for status endpoints."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


@pytest.fixture
def client() -> TestClient:
    """Create test client."""
    return TestClient(app)


def test_service_info(client: TestClient) -> None:
    """Test service info endpoint."""
    response = client.get("/api/v1/status/info")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "platform-api"
    assert data["version"] == "0.1.0"
    assert data["status"] == "running"


def test_readiness_detailed(client: TestClient) -> None:
    """Test detailed readiness endpoint."""
    response = client.get("/api/v1/status/ready-detailed")
    assert response.status_code == 200
    data = response.json()
    assert data["service"]["status"] == "healthy"
    assert data["components"]["api"] == "healthy"
    assert data["components"]["logging"] == "healthy"
    assert data["components"]["tracing"] == "healthy"
    assert data["ready"] is True
