"""Optional OpenTelemetry instrumentation helper."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter


def init_telemetry(service_name: str, enabled: bool = False) -> trace.Tracer:
    """Initialize OpenTelemetry tracer; uses no-op or console exporter when OTLP is disabled."""
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    if enabled:
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


@contextmanager
def traced_span(tracer: trace.Tracer, name: str, attributes: dict | None = None) -> Iterator[Any]:
    """Context manager to record a span with optional attributes."""
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, str(v))
        yield span
