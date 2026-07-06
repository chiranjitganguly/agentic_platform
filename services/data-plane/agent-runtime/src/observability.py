"""OpenTelemetry setup for Agent Runtime."""

from typing import Any, Optional

from opentelemetry import metrics, trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor

from src.config import Settings

_httpx_instrumented = False


def setup_observability(
    settings: Settings, app: Optional[Any] = None
) -> tuple[TracerProvider, MeterProvider]:
    """Set up OpenTelemetry tracing and metrics for Agent Runtime."""
    resource = Resource.create({
        "service.name": "agent-runtime",
        "deployment.environment": settings.environment,
    })

    trace_provider = TracerProvider(resource=resource)
    if settings.otel_enabled:
        jaeger_exporter = JaegerExporter(
            agent_host_name=settings.jaeger_agent_host,
            agent_port=settings.jaeger_agent_port,
        )
        trace_provider.add_span_processor(SimpleSpanProcessor(jaeger_exporter))
    trace.set_tracer_provider(trace_provider)

    metric_provider = MeterProvider(
        resource=resource,
        metric_readers=[PrometheusMetricReader()],
    )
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
    """Get a tracer instance."""
    return trace.get_tracer(name)


tracer = get_tracer(__name__)
