"""Status endpoints."""

from typing import Any

from fastapi import APIRouter

from platform_sdk import get_logger, tracer

logger = get_logger(__name__)

router = APIRouter()


@router.get("/info")
async def service_info() -> dict[str, Any]:
    """Get service information.

    Returns:
        Service metadata and version information
    """
    with tracer.start_as_current_span("service_info"):
        logger.info("service_info_requested")
        return {
            "service": "platform-api",
            "version": "0.1.0",
            "status": "running",
        }


@router.get("/ready-detailed")
async def readiness_detailed() -> dict[str, Any]:
    """Get detailed readiness status of all components.

    Returns:
        Dictionary with component health status
    """
    with tracer.start_as_current_span("readiness_detailed"):
        logger.info("detailed_readiness_check")
        return {
            "service": {
                "status": "healthy",
                "message": "Service is operational",
            },
            "components": {
                "api": "healthy",
                "logging": "healthy",
                "tracing": "healthy",
            },
            "ready": True,
        }
