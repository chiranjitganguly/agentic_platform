"""Metrics routes."""

from fastapi import APIRouter
from prometheus_client import REGISTRY, generate_latest

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("")
async def metrics() -> str:
    """Prometheus metrics."""
    return generate_latest(REGISTRY).decode("utf-8")
