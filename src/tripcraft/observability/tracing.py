"""OpenTelemetry distributed tracing setup for end-to-end request spans."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SpanExporter

from tripcraft.observability.pii import redact_pii_text

_INITIALIZED = False


def configure_tracing(
    service_name: str = "tripcraft-agent",
    exporter: SpanExporter | None = None,
) -> trace.Tracer:
    """Initialize OpenTelemetry TracerProvider once and return a named tracer."""
    global _INITIALIZED
    if not _INITIALIZED:
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(BatchSpanProcessor(exporter or ConsoleSpanExporter()))
        trace.set_tracer_provider(provider)
        _INITIALIZED = True
    return trace.get_tracer(service_name)


@contextmanager
def traced_span(
    span_name: str,
    attributes: dict[str, Any] | None = None,
) -> Iterator[trace.Span]:
    """Create a linked OpenTelemetry span with PII-safe attributes."""
    tracer = trace.get_tracer("tripcraft-agent")
    with tracer.start_as_current_span(span_name) as span:
        if attributes:
            for key, value in attributes.items():
                safe_val = redact_pii_text(str(value))
                span.set_attribute(key, safe_val)
        yield span
