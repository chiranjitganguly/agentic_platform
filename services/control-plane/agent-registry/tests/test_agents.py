"""Tests for agent endpoints."""

import pytest
from fastapi.testclient import TestClient

from src.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


def test_health_check(client):
    """Test health endpoints."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_root(client):
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "agent-registry"


def test_register_agent(client):
    """Test agent registration."""
    payload = {
        "name": "test-agent",
        "version": "1.0.0",
        "description": "Test agent",
        "owner_id": "user-123",
        "owner_name": "Test Owner",
        "owner_email": "owner@example.com",
        "capabilities": ["chat", "search"],
        "tags": ["test", "demo"],
    }
    response = client.post("/api/v1/agents", json=payload)
    assert response.status_code == 201
    assert response.json()["name"] == "test-agent"
