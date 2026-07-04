"""Useful decorators for async functions."""

import asyncio
import functools
import time
from typing import Any, Callable, TypeVar

from platform_sdk.logging import get_logger
from platform_sdk.observability import tracer

logger = get_logger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


def async_retry(
    max_attempts: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
) -> Callable:
    """Decorator for async retry with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts
        delay: Initial delay between attempts (seconds)
        backoff: Exponential backoff multiplier
        exceptions: Tuple of exceptions to catch

    Returns:
        Decorated async function
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            current_delay = delay

            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)

                except exceptions as e:
                    if attempt == max_attempts - 1:
                        logger.error(
                            "Max retry attempts exceeded",
                            func=func.__name__,
                            attempts=max_attempts,
                        )
                        raise

                    logger.warning(
                        "Retrying after error",
                        func=func.__name__,
                        attempt=attempt + 1,
                        delay=current_delay,
                        error=str(e),
                    )

                    await asyncio.sleep(current_delay)
                    current_delay *= backoff

        return wrapper  # type: ignore

    return decorator


def async_trace(operation_name: str = "") -> Callable:
    """Decorator for OpenTelemetry tracing of async functions.

    Args:
        operation_name: Name of traced operation (defaults to function name)

    Returns:
        Decorated async function
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            name = operation_name or func.__name__

            with tracer.start_as_current_span(name) as span:
                span.set_attribute("function", func.__name__)

                try:
                    result = await func(*args, **kwargs)
                    span.set_attribute("status", "success")
                    return result

                except Exception as e:
                    span.set_attribute("status", "error")
                    span.set_attribute("error.message", str(e))
                    raise

        return wrapper  # type: ignore

    return decorator


def rate_limit(calls: int = 10, period: float = 60.0) -> Callable:
    """Rate limiting decorator for async functions.

    Args:
        calls: Number of calls allowed
        period: Time period in seconds

    Returns:
        Decorated async function
    """

    def decorator(func: F) -> F:
        last_called = [0.0] * calls
        call_times = []

        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            now = time.time()

            # Remove old calls outside the period
            while call_times and call_times[0] < now - period:
                call_times.pop(0)

            # Check rate limit
            if len(call_times) >= calls:
                sleep_time = period - (now - call_times[0])
                logger.warning(
                    "Rate limit exceeded, waiting",
                    func=func.__name__,
                    sleep_time=sleep_time,
                )

                await asyncio.sleep(sleep_time)
                now = time.time()
                call_times.clear()

            call_times.append(now)
            return await func(*args, **kwargs)

        return wrapper  # type: ignore

    return decorator
