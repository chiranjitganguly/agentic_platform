"""Error handling middleware for consistent error responses."""

from typing import Callable

from fastapi import Request
from starlette.responses import JSONResponse

from platform_sdk.exceptions import PlatformError
from platform_sdk.logging import get_logger
from platform_sdk.models import ErrorResponse

logger = get_logger(__name__)


async def error_handler_middleware(request: Request, call_next: Callable) -> any:
    """Global error handling middleware.

    Catches exceptions and returns consistent error responses.

    Args:
        request: HTTP request
        call_next: Next middleware/handler

    Returns:
        HTTP response or error response
    """
    try:
        return await call_next(request)

    except PlatformError as e:
        # Map platform errors to HTTP status codes
        status_codes = {
            "VALIDATION_ERROR": 400,
            "NOT_FOUND": 404,
            "AUTHENTICATION_ERROR": 401,
            "AUTHORIZATION_ERROR": 403,
            "INVALID_REQUEST": 400,
            "EXTERNAL_SERVICE_ERROR": 503,
            "DATABASE_ERROR": 500,
            "CACHE_ERROR": 500,
            "CONFIGURATION_ERROR": 500,
        }

        status_code = status_codes.get(e.error_code, 500)

        logger.warning(
            "Platform error",
            error_code=e.error_code,
            message=e.message,
            status_code=status_code,
        )

        return JSONResponse(
            status_code=status_code,
            content=e.to_dict(),
        )

    except Exception as e:
        # Log unexpected errors
        logger.error(
            "Unhandled exception",
            error=str(e),
            error_type=type(e).__name__,
        )

        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error="Internal server error",
                code="INTERNAL_ERROR",
            ).model_dump(),
        )
