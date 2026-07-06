"""Shared Prometheus request-metrics middleware factory."""

import time
from typing import Callable

from fastapi import Request
from prometheus_client import Counter, Histogram


def create_metrics_middleware(service_name: str) -> Callable:
    """Build a request-metrics ASGI middleware for a service.

    Args:
        service_name: Prefix for the emitted metric names, e.g. "agent_registry".
            Must be unique per process — each call registers new Counter/Histogram
            instances in the default Prometheus registry.

    Returns:
        An ASGI-http middleware function suitable for `app.middleware("http")(...)`.
    """
    request_count = Counter(
        f"{service_name}_requests_total",
        "Total API requests",
        ["method", "endpoint", "status"],
    )
    request_duration = Histogram(
        f"{service_name}_request_duration_seconds",
        "API request duration",
        ["method", "endpoint"],
    )

    async def metrics_middleware(request: Request, call_next: Callable) -> any:
        start_time = time.time()
        endpoint = request.url.path

        try:
            response = await call_next(request)
            status = response.status_code
            duration = time.time() - start_time

            request_count.labels(method=request.method, endpoint=endpoint, status=status).inc()
            request_duration.labels(method=request.method, endpoint=endpoint).observe(duration)

            return response
        except Exception:
            request_count.labels(method=request.method, endpoint=endpoint, status=500).inc()
            raise

    return metrics_middleware
