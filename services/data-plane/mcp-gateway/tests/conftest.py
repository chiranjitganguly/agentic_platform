"""Shared pytest fixtures for MCP Gateway tests.

Starts the echo-tools sample MCP server as a subprocess for the
duration of the test session, so tests exercise the real MCP protocol
over HTTP rather than mocking it.
"""

import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ECHO_SERVER_DIR = Path(__file__).parent.parent.parent.parent / "sample-mcp-servers" / "echo-tools"
TEST_API_KEY = "test-server-key"


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def echo_server_url() -> str:
    """Start the echo-tools MCP server and yield its base URL."""
    port = _find_free_port()
    env = {"MCP_SERVER_API_KEY": TEST_API_KEY, "PYTHONPATH": str(ECHO_SERVER_DIR / "src")}

    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.server:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(ECHO_SERVER_DIR),
        env={**env},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(f"{base_url}/health/live", timeout=0.5)
            if resp.status_code == 200:
                break
        except httpx.ConnectError:
            time.sleep(0.2)
    else:
        process.terminate()
        raise RuntimeError("echo-tools MCP server did not become healthy in time")

    yield base_url

    process.terminate()
    process.wait(timeout=5)


@pytest.fixture
def echo_server_api_key() -> str:
    """API key the echo-tools server accepts."""
    return TEST_API_KEY
