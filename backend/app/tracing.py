"""OpenTelemetry tracing setup for the FastAPI backend.

Traces are exported over OTLP/HTTP using the endpoint and headers configured in
``backend/.env``. Only incoming HTTP requests are instrumented; request bodies, uploaded
images, prompts, API keys, and headers are never captured (the FastAPI instrumentation
does not record bodies, and header capture is left disabled).
"""

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.util.re import parse_env_headers

SERVICE_NAME = "nutrilens-backend"
TRACER_NAME = "nutrilens-backend"
_TRACES_PATH = "v1/traces"


def get_tracer() -> trace.Tracer:
    """Return a tracer bound to the configured global TracerProvider.

    No new provider is created: ``get_tracer`` resolves against the provider installed by
    :func:`configure_tracing` at application startup.
    """
    return trace.get_tracer(TRACER_NAME)


def _traces_endpoint(base_url: str) -> str | None:
    """Build the full OTLP/HTTP traces endpoint from a configured base URL.

    Returns ``None`` when no base URL is configured so the exporter falls back to its
    own default resolution.
    """
    base = base_url.strip()
    if not base:
        return None
    return f"{base.removesuffix('/')}/{_TRACES_PATH}"


def configure_tracing(app: FastAPI) -> TracerProvider:
    """Configure the tracer provider, OTLP exporter, and FastAPI instrumentation.

    Returns the provider so the caller can shut it down (flushing pending spans) when the
    application stops.
    """
    # Imported lazily: app.config imports app.services.usda, which imports this module.
    from app.config import settings

    resource = Resource.create({"service.name": SERVICE_NAME})
    provider = TracerProvider(resource=resource)

    exporter = OTLPSpanExporter(
        endpoint=_traces_endpoint(settings.otel_exporter_otlp_endpoint),
        headers=parse_env_headers(settings.otel_exporter_otlp_headers, liberal=True),
    )
    provider.add_span_processor(BatchSpanProcessor(exporter))

    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)

    return provider
