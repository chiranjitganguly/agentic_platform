"""A2A authentication: server-side JWT verification and client-side token attachment.

Uses the platform's existing JWTManager (HS256, shared secret_key) as the
bearer token scheme for A2A requests, rather than inventing a separate
auth mechanism -- an agent's A2A endpoint trusts the same tokens as the
rest of the platform.
"""

from typing import Optional

from a2a.auth.user import User
from a2a.server.apps.jsonrpc.jsonrpc_app import CallContextBuilder
from a2a.server.context import ServerCallContext
from fastapi import HTTPException, Request, status

from platform_sdk.auth.jwt import JWTManager
from platform_sdk.exceptions import AuthenticationError
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class JWTAuthenticatedUser(User):
    """A2A User backed by a verified platform JWT's subject claim."""

    def __init__(self, subject: str, claims: dict) -> None:
        """Initialize the authenticated user.

        Args:
            subject: The JWT's "sub" claim (caller's identity)
            claims: Full decoded JWT payload, for callers that need more than the subject
        """
        self._subject = subject
        self.claims = claims

    @property
    def is_authenticated(self) -> bool:
        """A JWTAuthenticatedUser only ever exists once a token has verified successfully."""
        return True

    @property
    def user_name(self) -> str:
        """The verified caller's identity (JWT subject)."""
        return self._subject


class JWTCallContextBuilder(CallContextBuilder):
    """Verifies the Authorization: Bearer <jwt> header on every A2A request.

    Raises HTTPException(401) for missing/invalid/expired tokens, which
    a2a-sdk's JSONRPCApplication re-raises as a genuine HTTP 401 response
    (confirmed by reproduction: it only special-cases HTTPException(413)
    for oversized payloads and re-raises everything else, rather than
    swallowing it into a generic JSON-RPC error).

    Agent card discovery (GET /.well-known/agent.json) is not covered by
    this builder -- a2a-sdk only invokes CallContextBuilder for the RPC
    endpoint, so the card itself is always publicly discoverable, matching
    the A2A spec's expectation that capability discovery precedes auth.
    """

    def __init__(self, jwt_manager: JWTManager) -> None:
        """Initialize with the platform's JWT manager.

        Args:
            jwt_manager: Verifies bearer tokens against the platform's shared secret
        """
        self.jwt_manager = jwt_manager

    def build(self, request: Request) -> ServerCallContext:
        """Verify the request's bearer token and build a call context.

        Args:
            request: Incoming Starlette request

        Returns:
            ServerCallContext with a JWTAuthenticatedUser attached

        Raises:
            HTTPException: 401 if the Authorization header is missing or the token is invalid
        """
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or malformed Authorization header; expected 'Bearer <token>'",
            )

        token = auth_header.removeprefix("Bearer ")

        try:
            claims = self.jwt_manager.verify_token(token)
        except AuthenticationError as e:
            logger.warning("a2a_auth_rejected", error=str(e))
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e)) from e

        subject = claims.get("sub")
        if not subject:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject claim")

        return ServerCallContext(user=JWTAuthenticatedUser(subject=subject, claims=claims))


def build_authenticated_headers(jwt_manager: JWTManager, subject: str) -> dict[str, str]:
    """Create an Authorization header carrying a fresh platform JWT.

    Intended for one-off calls; long-lived clients (see a2a_support.client)
    should mint a token once and reuse it for the client's lifetime rather
    than calling this per-request.

    Args:
        jwt_manager: Issues the token
        subject: Identity to embed as the token's "sub" claim (e.g. the calling agent's name)

    Returns:
        A single-entry dict suitable for httpx.AsyncClient(headers=...)
    """
    token = jwt_manager.create_access_token(subject=subject)
    return {"Authorization": f"Bearer {token}"}


__all__ = ["JWTAuthenticatedUser", "JWTCallContextBuilder", "build_authenticated_headers"]
