"""Gateway middleware."""

import time
from fastapi import Request
from prometheus_client import Counter, Histogram
from collections import defaultdict

# Metrics
gateway_requests = Counter(
    "api_gateway_requests_total",
    "Total gateway requests",
    ["method", "route", "status"],
)

gateway_request_duration = Histogram(
    "api_gateway_request_duration_seconds",
    "Gateway request duration",
    ["method", "route"],
)

upstream_requests = Counter(
    "api_gateway_upstream_requests_total",
    "Upstream service requests",
    ["service", "method", "status"],
)

# Rate limiting state
rate_limit_state = defaultdict(lambda: {"count": 0, "reset_time": time.time() + 60})


async def metrics_middleware(request: Request, call_next):
    """Track gateway request metrics."""
    start_time = time.time()
    route = request.url.path

    try:
        response = await call_next(request)
        status = response.status_code
        duration = time.time() - start_time

        gateway_requests.labels(method=request.method, route=route, status=status).inc()
        gateway_request_duration.labels(method=request.method, route=route).observe(duration)

        return response
    except Exception as e:
        gateway_requests.labels(method=request.method, route=route, status=500).inc()
        raise


async def rate_limit_middleware(request: Request, call_next):
    """Simple rate limiting middleware."""
    client_ip = request.client.host if request.client else "unknown"
    current_time = time.time()

    # Check if we need to reset the counter
    if current_time > rate_limit_state[client_ip]["reset_time"]:
        rate_limit_state[client_ip] = {"count": 0, "reset_time": current_time + 60}

    # Check rate limit (1000 requests per minute per IP)
    if rate_limit_state[client_ip]["count"] >= 1000:
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})

    rate_limit_state[client_ip]["count"] += 1
    response = await call_next(request)
    return response


__all__ = ["metrics_middleware", "rate_limit_middleware"]
