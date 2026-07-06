"""OpenTelemetry setup and instrumentation."""

from typing import Any, Optional

from opentelemetry import metrics, trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from platform_sdk.config import Settings

_httpx_instrumented = False


def setup_observability(
    settings: Settings, app: Optional[Any] = None
) -> tuple[TracerProvider, MeterProvider]:
    """Set up OpenTelemetry tracing and metrics.

    Args:
        settings: Platform settings
        app: Optional FastAPI app instance. When given, incoming requests are
            auto-instrumented (spans created for every route). Outgoing httpx
            calls are always instrumented process-wide, regardless of `app`.

    Returns:
        Tuple of (TracerProvider, MeterProvider)
    """
    # Create resource with service information
    resource = Resource.create({
        "service.name": settings.otel_service_name,
        "service.version": settings.version,
        "deployment.environment": settings.environment,
    })

    # Set up Jaeger exporter if enabled
    if settings.jaeger_enabled:
        jaeger_exporter = JaegerExporter(
            agent_host_name=settings.jaeger_agent_host,
            agent_port=settings.jaeger_agent_port,
        )

        # Create and set tracer provider
        trace_provider = TracerProvider(resource=resource)
        trace_provider.add_span_processor(SimpleSpanProcessor(jaeger_exporter))
        trace.set_tracer_provider(trace_provider)
    else:
        trace_provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(trace_provider)

    # Set up Prometheus exporter if enabled
    if settings.prometheus_enabled:
        prometheus_reader = PrometheusMetricReader()
        metric_provider = MeterProvider(
            resource=resource,
            metric_readers=[prometheus_reader],
        )
    else:
        metric_provider = MeterProvider(resource=resource)

    metrics.set_meter_provider(metric_provider)

    global _httpx_instrumented
    if not _httpx_instrumented:
        HTTPXClientInstrumentor().instrument()
        _httpx_instrumented = True

    if app is not None:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)

    return trace_provider, metric_provider


def get_tracer(name: str = __name__) -> trace.Tracer:
    """Get a tracer instance.

    Args:
        name: Tracer name (typically module __name__)

    Returns:
        Configured tracer
    """
    return trace.get_tracer(name)


def get_meter(name: str = __name__) -> metrics.Meter:
    """Get a meter instance.

    Args:
        name: Meter name (typically module __name__)

    Returns:
        Configured meter
    """
    return metrics.get_meter(name)


# Module-level instances
tracer = get_tracer(__name__)
meter = get_meter(__name__)
