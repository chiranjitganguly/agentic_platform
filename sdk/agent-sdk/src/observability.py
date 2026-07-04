"""OpenTelemetry setup and utilities."""

from typing import Optional

from opentelemetry import metrics, trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor


def setup_observability(
    service_name: str,
    jaeger_host: str = "localhost",
    jaeger_port: int = 6831,
    prometheus_port: int = 8000,
) -> tuple[TracerProvider, MeterProvider]:
    """Set up OpenTelemetry tracing and metrics.

    Args:
        service_name: Name of the service for telemetry
        jaeger_host: Jaeger agent host
        jaeger_port: Jaeger agent port
        prometheus_port: Prometheus metrics port

    Returns:
        Tuple of (TracerProvider, MeterProvider)
    """
    # Set up Jaeger exporter
    jaeger_exporter = JaegerExporter(
        agent_host_name=jaeger_host,
        agent_port=jaeger_port,
    )

    # Set up trace provider
    trace_provider = TracerProvider()
    trace_provider.add_span_processor(SimpleSpanProcessor(jaeger_exporter))
    trace.set_tracer_provider(trace_provider)

    # Set up Prometheus exporter
    prometheus_reader = PrometheusMetricReader()

    # Set up metric provider
    metric_provider = MeterProvider(metric_readers=[prometheus_reader])
    metrics.set_meter_provider(metric_provider)

    return trace_provider, metric_provider


def get_tracer(name: str = __name__) -> trace.Tracer:
    """Get a tracer instance."""
    return trace.get_tracer(name)


def get_meter(name: str = __name__) -> metrics.Meter:
    """Get a meter instance."""
    return metrics.get_meter(name)


# Module-level tracer
tracer = get_tracer(__name__)
