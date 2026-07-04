"""Middleware for Platform API Service."""

from fastapi import Request
from prometheus_client import Counter, Histogram
import time

# Metrics
request_count = Counter(
    "platform_api_requests_total",
    "Total API requests",
    ["method", "endpoint", "status"],
)

request_duration = Histogram(
    "platform_api_request_duration_seconds",
    "API request duration",
    ["method", "endpoint"],
)


async def metrics_middleware(request: Request, call_next):
    """Middleware to track request metrics."""
    start_time = time.time()
    endpoint = request.url.path

    try:
        response = await call_next(request)
        status = response.status_code
        duration = time.time() - start_time

        request_count.labels(
            method=request.method,
            endpoint=endpoint,
            status=status,
        ).inc()

        request_duration.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(duration)

        return response

    except Exception as e:
        request_count.labels(
            method=request.method,
            endpoint=endpoint,
            status=500,
        ).inc()
        raise


__all__ = ["metrics_middleware", "request_count", "request_duration"]
