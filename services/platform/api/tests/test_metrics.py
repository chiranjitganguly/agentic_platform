"""Tests for metrics endpoint."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


@pytest.fixture
def client() -> TestClient:
    """Create test client."""
    return TestClient(app)


def test_metrics_endpoint(client: TestClient) -> None:
    """Test metrics endpoint returns Prometheus metrics."""
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/plain; charset=utf-8"

    # Check for expected metrics
    content = response.text
    assert "platform_api_requests_total" in content
    assert "platform_api_request_duration_seconds" in content


def test_metrics_after_requests(client: TestClient) -> None:
    """Test metrics are recorded after requests."""
    # Make some requests
    client.get("/health/live")
    client.get("/api/v1/status/info")

    # Get metrics
    response = client.get("/metrics")
    assert response.status_code == 200
    content = response.text

    # Should have recorded requests
    assert "platform_api_requests_total" in content
    assert "GET" in content
