"""Authentication middleware for FastAPI."""

from typing import Callable

from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from platform_sdk.auth.jwt import JWTManager
from platform_sdk.config import get_settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


async def auth_middleware(request: Request, call_next: Callable) -> any:
    """Authentication middleware.

    Validates JWT tokens in Authorization header.

    Args:
        request: HTTP request
        call_next: Next middleware/handler

    Returns:
        HTTP response
    """
    # Skip auth for public endpoints
    public_paths = ["/health/live", "/health/ready", "/docs", "/openapi.json"]

    if request.url.path in public_paths:
        return await call_next(request)

    # Get token from header
    auth_header = request.headers.get("Authorization")

    if not auth_header:
        return JSONResponse(
            status_code=401,
            content={"error": "Missing authorization header", "code": "AUTHENTICATION_ERROR"},
        )

    try:
        scheme, token = auth_header.split()

        if scheme.lower() != "bearer":
            return JSONResponse(
                status_code=401,
                content={"error": "Invalid authorization scheme", "code": "AUTHENTICATION_ERROR"},
            )

        # Verify token
        jwt_manager = JWTManager(get_settings())
        payload = jwt_manager.verify_token(token)

        # Store in request state for downstream handlers
        request.state.user_id = payload.get("sub")
        request.state.token_payload = payload

        return await call_next(request)

    except ValueError:
        return JSONResponse(
            status_code=401,
            content={"error": "Invalid authorization header format", "code": "AUTHENTICATION_ERROR"},
        )
    except Exception as e:
        logger.warning("Authentication failed", error=str(e))
        return JSONResponse(
            status_code=401,
            content={"error": "Authentication failed", "code": "AUTHENTICATION_ERROR"},
        )


def require_auth(request: Request) -> dict:
    """Dependency to require authentication in route handler.

    Args:
        request: HTTP request

    Returns:
        Token payload

    Raises:
        HTTPException: If not authenticated
    """
    if not hasattr(request.state, "token_payload"):
        raise HTTPException(status_code=401, detail="Not authenticated")

    return request.state.token_payload
