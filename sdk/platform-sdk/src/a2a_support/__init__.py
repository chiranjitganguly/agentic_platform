"""A2A (Agent2Agent) protocol support for the platform.

Built on the official `a2a-sdk` package. Provides:
  - server.mount_a2a: add A2A routes (Agent Card discovery + JSON-RPC)
    to an agent's existing FastAPI application
  - auth.JWTCallContextBuilder: server-side bearer token verification
    using the platform's existing JWTManager
  - client.A2AAgentClient: discovery, request routing, streaming, and
    timeout handling for calling another agent over A2A
"""

from platform_sdk.a2a_support.auth import (
    JWTAuthenticatedUser,
    JWTCallContextBuilder,
    build_authenticated_headers,
)
from platform_sdk.a2a_support.client import (
    A2AAgentClient,
    A2ARemoteAgentError,
    A2ARemoteAgentTimeoutError,
    A2ARemoteAgentUnavailableError,
)
from platform_sdk.a2a_support.server import mount_a2a

__all__ = [
    "mount_a2a",
    "JWTAuthenticatedUser",
    "JWTCallContextBuilder",
    "build_authenticated_headers",
    "A2AAgentClient",
    "A2ARemoteAgentError",
    "A2ARemoteAgentTimeoutError",
    "A2ARemoteAgentUnavailableError",
]
