"""Inbound authentication for the MCP Gateway API.

Two distinct authentication boundaries exist in this service:

1. Inbound: callers (agents, other platform services) authenticating
   TO this gateway. Handled here via a shared-secret gateway API key,
   consistent with the platform's internal service-to-service auth
   pattern until a dedicated JWT-based service identity mechanism is
   implemented (no such service exists yet in this platform).
2. Outbound: this gateway authenticating to each registered MCP
   server. Handled per-server in src/config.MCPServerConfig.api_key
   and attached by src/mcp_client.MCPClient._headers().

Kept separate so a caller's gateway credentials are never confused
with, or leaked as, the credentials used to reach a specific MCP
server.
"""

from typing import Optional

from fastapi import Header, HTTPException, status

from src.config import GatewaySettings

GATEWAY_API_KEY_HEADER = "X-Gateway-API-Key"


def verify_gateway_api_key(
    settings: GatewaySettings,
    provided_key: Optional[str],
) -> None:
    """Verify an inbound request's gateway API key.

    If no gateway API key is configured (development default), all
    requests are allowed and this is a no-op, matching how other
    platform services default to open access locally.

    Args:
        settings: Current gateway settings
        provided_key: Value of the X-Gateway-API-Key header, if present

    Raises:
        HTTPException: 401 if a key is configured and the provided one doesn't match
    """
    if not settings.gateway_api_key:
        return

    if provided_key != settings.gateway_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "Unauthorized", "code": "UNAUTHORIZED"},
        )


async def require_gateway_api_key(
    x_gateway_api_key: Optional[str] = Header(default=None, alias=GATEWAY_API_KEY_HEADER),
) -> None:
    """FastAPI dependency enforcing the gateway API key on protected routes.

    Reads settings fresh on each request (via get_gateway_settings) so
    that rotating MCP_GATEWAY_API_KEY only requires a service restart,
    consistent with how server registration already works.
    """
    from src.config import get_gateway_settings

    settings = get_gateway_settings()
    verify_gateway_api_key(settings, x_gateway_api_key)


__all__ = ["require_gateway_api_key", "verify_gateway_api_key", "GATEWAY_API_KEY_HEADER"]
