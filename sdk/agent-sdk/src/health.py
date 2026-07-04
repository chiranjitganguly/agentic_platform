"""Health check utilities."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel


class HealthStatus(str, Enum):
    """Health status enum."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class HealthCheckResponse(BaseModel):
    """Health check response model."""

    status: HealthStatus
    checks: dict[str, Any] = {}
    message: Optional[str] = None


async def health_check(
    checks: Optional[dict[str, Any]] = None,
) -> HealthCheckResponse:
    """Generate a health check response.

    Args:
        checks: Dictionary of check names to results

    Returns:
        HealthCheckResponse with current health status
    """
    checks = checks or {}

    # Determine overall status
    if all(v is True for v in checks.values()):
        status = HealthStatus.HEALTHY
    elif all(v is False for v in checks.values()):
        status = HealthStatus.UNHEALTHY
    else:
        status = HealthStatus.DEGRADED

    return HealthCheckResponse(status=status, checks=checks)
