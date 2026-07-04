"""API routes for Platform API Service."""

from fastapi import APIRouter

from .health import router as health_router
from .status import router as status_router

# Create main router
router = APIRouter()

# Include sub-routers
router.include_router(health_router, prefix="/health", tags=["health"])
router.include_router(status_router, prefix="/status", tags=["status"])

__all__ = ["router"]
