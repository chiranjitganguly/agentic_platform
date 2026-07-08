"""API Gateway Service - Central routing and orchestration layer."""

import httpx
from typing import Optional
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from prometheus_client import REGISTRY, generate_latest

from platform_sdk import (
    Settings,
    get_logger,
    setup_logging,
    setup_observability,
    tracer,
    error_handler_middleware,
    correlation_id_middleware,
)

from src.config import get_gateway_config
from src.middleware import metrics_middleware, rate_limit_middleware
from src.api import router as routes_router

settings = Settings()
setup_logging(settings.log_level, settings.log_format)

logger = get_logger(__name__)
gateway_config = get_gateway_config()

# Create FastAPI app
app = FastAPI(
    title="API Gateway",
    description="Central API Gateway for Enterprise Agent Platform",
    version="0.1.0",
    docs_url="/gateway/docs",
    redoc_url="/gateway/redoc",
    openapi_url="/gateway/openapi.json",
)
setup_observability(settings, app=app)

# Register middleware as ASGI-http middleware functions (not classes), so we use
# app.middleware("http") instead of add_middleware(). Execution wraps in reverse
# registration order, so register in the order we want them to execute outermost-in:
# error handling first (outermost), then correlation ID, then metrics, then rate limiting.
app.middleware("http")(rate_limit_middleware)
app.middleware("http")(metrics_middleware)
app.middleware("http")(correlation_id_middleware)
app.middleware("http")(error_handler_middleware)

# Include router
app.include_router(routes_router, prefix="/gateway")


@app.on_event("startup")
async def startup_event() -> None:
    """Application startup event."""
    logger.info("api_gateway_startup", version="0.1.0")
    with tracer.start_as_current_span("startup"):
        # Test connectivity to upstream services
        async with httpx.AsyncClient(timeout=5.0) as client:
            for service_name, service_config in gateway_config.services.items():
                try:
                    response = await client.get(f"{service_config.base_url}{service_config.health_check_path}")
                    if response.status_code == 200:
                        logger.info("service_healthy", service=service_name)
                    else:
                        logger.warning("service_unhealthy", service=service_name, status=response.status_code)
                except Exception as e:
                    logger.warning("service_unreachable", service=service_name, error=str(e))


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Application shutdown event."""
    logger.info("api_gateway_shutdown")


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "api-gateway",
        "version": "0.1.0",
        "status": "running",
        "docs": "http://localhost:6000/gateway/docs",
    }


async def gateway_route(request: Request, path: str) -> StreamingResponse:
    """
    Universal routing endpoint - routes all requests to appropriate backend service.

    Request paths are mapped based on prefix:
    - /platform/* → Platform API
    - /agents/* → Agent Registry
    - /llm/* → LiteLLM Proxy
    - /mcp/* → MCP Gateway
    """
    with tracer.start_as_current_span("route_request") as span:
        span.set_attribute("path", path)
        span.set_attribute("method", request.method)

        logger.info(
            "routing_request",
            path=path,
            method=request.method,
            request_id=getattr(request.state, "request_id", None),
        )

        # Determine which service to route to based on path prefix
        service_name: Optional[str] = None
        target_path = path

        if path.startswith("platform/"):
            service_name = "platform-api"
            target_path = path.replace("platform/", "", 1)
        elif path.startswith("agents/"):
            service_name = "agent-registry"
            target_path = path  # Keep full path
        elif path.startswith("llm/"):
            service_name = "litellm"
            target_path = path.replace("llm/", "", 1)
        elif path.startswith("mcp-registry/"):
            service_name = "mcp-registry"
            target_path = path.replace("mcp-registry/", "", 1)
        elif path.startswith("mcp/"):
            service_name = "mcp-gateway"
            target_path = path.replace("mcp/", "", 1)
        else:
            # Default to platform-api for root paths
            service_name = "platform-api"
            target_path = path

        service_config = gateway_config.services.get(service_name)
        if not service_config or not service_config.enabled:
            logger.error("service_not_found", service=service_name)
            raise HTTPException(status_code=503, detail=f"Service {service_name} not available")

        # Prepare target URL
        target_url = f"{service_config.base_url}/{service_config.prefix}/{target_path}"
        if request.url.query:
            target_url += f"?{request.url.query}"

        logger.info("forwarding_request", service=service_name, target_url=target_url)

        # Read request body
        body = await request.body()

        # Forward headers (except host)
        headers = dict(request.headers)
        headers.pop("host", None)
        headers["x-forwarded-for"] = request.client.host if request.client else "unknown"
        headers["x-forwarded-proto"] = "https" if request.url.scheme == "https" else "http"
        headers["x-forwarded-host"] = request.url.hostname or "unknown"

        # Make request to upstream service
        try:
            async with httpx.AsyncClient(timeout=service_config.timeout) as client:
                response = await client.request(
                    method=request.method,
                    url=target_url,
                    content=body,
                    headers=headers,
                    follow_redirects=True,
                )

                logger.info(
                    "upstream_response",
                    service=service_name,
                    status=response.status_code,
                    content_length=len(response.content),
                )

                # Stream response back to client
                return StreamingResponse(
                    iter([response.content]),
                    status_code=response.status_code,
                    headers=dict(response.headers),
                    media_type=response.headers.get("content-type"),
                )

        except httpx.TimeoutException:
            logger.error("upstream_timeout", service=service_name, url=target_url)
            raise HTTPException(status_code=504, detail=f"Gateway timeout to {service_name}")
        except Exception as e:
            logger.error("upstream_error", service=service_name, error=str(e))
            raise HTTPException(status_code=502, detail=f"Bad gateway: {service_name} error")


@app.get("/metrics")
async def metrics() -> str:
    """Prometheus metrics endpoint."""
    return generate_latest(REGISTRY).decode("utf-8")


@app.get("/health/live")
async def liveness() -> dict:
    """Liveness probe."""
    with tracer.start_as_current_span("health_live"):
        return {
            "status": "healthy",
            "message": "Gateway is running",
            "checks": {"gateway": True},
        }


@app.get("/health/ready")
async def readiness() -> dict:
    """Readiness probe - checks upstream services."""
    with tracer.start_as_current_span("health_ready"):
        upstream_status = {}

        async with httpx.AsyncClient(timeout=5.0) as client:
            for service_name, service_config in gateway_config.services.items():
                try:
                    response = await client.get(f"{service_config.base_url}{service_config.health_check_path}")
                    upstream_status[service_name] = response.status_code == 200
                except Exception:
                    upstream_status[service_name] = False

        all_healthy = all(upstream_status.values())
        return {
            "status": "healthy" if all_healthy else "degraded",
            "message": "All services ready" if all_healthy else "Some services unavailable",
            "checks": {
                "gateway": True,
                **upstream_status,
            },
        }


# Registered last, deliberately: FastAPI matches routes in registration
# order, and this catch-all matches every path including /health/live,
# /health/ready, and /metrics. Registering it before those (as originally
# written) swallowed all three -- /health/live never reached its own
# handler above, fell into this catch-all instead, got forwarded upstream
# to platform-api (which has no such route), and 404'd. Confirmed by
# reproduction: the gateway's own healthcheck failed with "404 Not Found"
# for a route that unquestionably exists in this file.
app.add_api_route(
    "/{path:path}",
    gateway_route,
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=settings.api_host,
        port=6000,
        workers=settings.api_workers,
    )
