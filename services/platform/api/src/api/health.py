"""Health check endpoints."""

from fastapi import APIRouter

from platform_sdk import HealthResponse, get_logger, tracer

logger = get_logger(__name__)

router = APIRouter()


@router.get("/live")
async def liveness() -> HealthResponse:
    """Liveness probe - is the service running?

    Returns:
        Health status indicating if service is alive
    """
    with tracer.start_as_current_span("health_live"):
        logger.info("liveness_probe")
        return HealthResponse(
            status="healthy",
            message="Service is running",
            checks={"service": True},
        )


@router.get("/ready")
async def readiness() -> HealthResponse:
    """Readiness probe - is the service ready to accept traffic?

    Returns:
        Health status indicating if service is ready
    """
    with tracer.start_as_current_span("health_ready"):
        logger.info("readiness_probe")
        return HealthResponse(
            status="healthy",
            message="Service is ready to accept requests",
            checks={"service": True},
        )
