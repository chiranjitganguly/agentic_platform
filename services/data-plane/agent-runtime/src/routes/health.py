"""Health check routes."""

from fastapi import APIRouter

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def liveness() -> dict[str, str]:
    """Liveness probe - is the service running?"""
    return {"status": "alive"}


@router.get("/ready")
async def readiness() -> dict[str, str]:
    """Readiness probe - is the service ready to accept traffic?"""
    return {"status": "ready"}
