"""Dependency injection for Platform API Service."""

from typing import Annotated

from fastapi import Depends, Request

from platform_sdk import get_logger, tracer

logger = get_logger(__name__)


async def get_request_id(request: Request) -> str:
    """Get or generate request ID from headers.

    Args:
        request: HTTP request

    Returns:
        Request ID
    """
    request_id = request.headers.get(
        "X-Request-ID",
        request.headers.get("X-Correlation-ID", "unknown"),
    )
    return request_id


async def get_user_id(request: Request) -> str | None:
    """Get user ID from request context.

    Args:
        request: HTTP request

    Returns:
        User ID or None if not authenticated
    """
    if hasattr(request.state, "user_id"):
        return request.state.user_id
    return None


# Type aliases for dependency injection
RequestID = Annotated[str, Depends(get_request_id)]
UserID = Annotated[str | None, Depends(get_user_id)]

__all__ = ["get_request_id", "get_user_id", "RequestID", "UserID"]
