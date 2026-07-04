"""Tracing utilities and decorators."""

from contextlib import asynccontextmanager, contextmanager
from functools import wraps
from typing import Any, AsyncIterator, Generator, Optional

from opentelemetry import trace

tracer = trace.get_tracer(__name__)


@contextmanager
def trace_span(name: str, attributes: Optional[dict[str, Any]] = None) -> Generator[Any, None, None]:
    """Context manager for creating a span.

    Args:
        name: Name of the span
        attributes: Span attributes

    Yields:
        The span object
    """
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)
        yield span


@asynccontextmanager
async def async_trace_span(
    name: str,
    attributes: Optional[dict[str, Any]] = None,
) -> AsyncIterator[Any]:
    """Async context manager for creating a span.

    Args:
        name: Name of the span
        attributes: Span attributes

    Yields:
        The span object
    """
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)
        yield span


def traced(name: Optional[str] = None, attributes: Optional[dict[str, Any]] = None) -> Any:
    """Decorator for tracing function calls.

    Args:
        name: Name of the span (defaults to function name)
        attributes: Span attributes

    Returns:
        Decorated function
    """

    def decorator(func: Any) -> Any:
        span_name = name or func.__name__

        if asyncio.iscoroutinefunction(func):

            @wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                async with async_trace_span(span_name, attributes):
                    return await func(*args, **kwargs)

            return async_wrapper

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            with trace_span(span_name, attributes):
                return func(*args, **kwargs)

        return wrapper

    return decorator


import asyncio
