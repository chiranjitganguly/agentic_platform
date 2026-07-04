"""Gateway API routes."""

from fastapi import APIRouter, Depends
import httpx

from platform_sdk import get_logger, tracer
from src.config import GatewayConfig, get_gateway_config
from src.models import GatewayHealthResponse

logger = get_logger(__name__)

router = APIRouter(prefix="", tags=["gateway"])


@router.get("/health/live", response_model=dict)
async def gateway_liveness() -> dict:
    """Gateway liveness probe."""
    with tracer.start_as_current_span("gateway_health_live"):
        logger.info("gateway_liveness_check")
        return {
            "status": "healthy",
            "message": "Gateway is alive",
        }


@router.get("/health/ready", response_model=dict)
async def gateway_readiness(config: GatewayConfig = Depends(get_gateway_config)) -> dict:
    """Gateway readiness probe - check upstream services."""
    with tracer.start_as_current_span("gateway_health_ready"):
        logger.info("gateway_readiness_check")

        upstream_status = {}
        async with httpx.AsyncClient(timeout=5.0) as client:
            for service_name, service_config in config.services.items():
                try:
                    response = await client.get(
                        f"{service_config.base_url}{service_config.health_check_path}"
                    )
                    upstream_status[service_name] = response.status_code == 200
                except Exception as e:
                    logger.warning("service_health_check_failed", service=service_name, error=str(e))
                    upstream_status[service_name] = False

        all_healthy = all(upstream_status.values())
        return {
            "status": "healthy" if all_healthy else "degraded",
            "message": "All services ready" if all_healthy else "Some services unavailable",
            "checks": {"gateway": True, **upstream_status},
        }


@router.get("/routes", response_model=dict)
async def list_routes(config: GatewayConfig = Depends(get_gateway_config)) -> dict:
    """List configured routes."""
    with tracer.start_as_current_span("list_routes"):
        routes = {
            service_name: {
                "prefix": service_config.prefix,
                "base_url": service_config.base_url,
                "enabled": service_config.enabled,
                "health_check": service_config.health_check_path,
            }
            for service_name, service_config in config.services.items()
        }
        return {"routes": routes}


__all__ = ["router"]
