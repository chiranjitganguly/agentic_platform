"""Correlation ID middleware for distributed tracing."""

import uuid
from typing import Callable

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware


async def correlation_id_middleware(request: Request, call_next: Callable) -> any:
    """Correlation ID middleware for request tracing.

    Generates or extracts correlation ID and stores in request state.

    Args:
        request: HTTP request
        call_next: Next middleware/handler

    Returns:
        HTTP response
    """
    # Get or generate correlation ID
    correlation_id = request.headers.get(
        "X-Correlation-ID",
        str(uuid.uuid4()),
    )

    # Store in request state
    request.state.correlation_id = correlation_id

    # Call next handler
    response = await call_next(request)

    # Add to response header
    response.headers["X-Correlation-ID"] = correlation_id

    return response


def get_correlation_id(request: Request) -> str:
    """Get correlation ID from request.

    Args:
        request: HTTP request

    Returns:
        Correlation ID
    """
    return getattr(request.state, "correlation_id", str(uuid.uuid4()))
