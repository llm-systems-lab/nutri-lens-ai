"""OpenTelemetry metrics setup for the FastAPI backend.

Metrics are exported over OTLP/HTTP using the endpoint and headers configured in
``backend/.env``. Only low-cardinality attributes are recorded; user data (filenames,
ingredient names, prompts, images, API keys) is never attached to a measurement.
"""

from opentelemetry import metrics
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.util.re import parse_env_headers

SERVICE_NAME = "nutrilens-backend"
METER_NAME = "nutrilens-backend"
_METRICS_PATH = "v1/metrics"

_meter = metrics.get_meter(METER_NAME)

analysis_requests = _meter.create_counter(
    "analysis.requests",
    unit="{request}",
    description="Number of food-photo analysis requests.",
)
analysis_errors = _meter.create_counter(
    "analysis.errors",
    unit="{error}",
    description="Number of failed food-photo analyses.",
)
analysis_duration = _meter.create_histogram(
    "analysis.duration",
    unit="s",
    description="Duration of a food-photo analysis, in seconds.",
)
gemini_duration = _meter.create_histogram(
    "gemini.duration",
    unit="s",
    description="Duration of the Gemini image-analysis call, in seconds.",
)
usda_lookup_duration = _meter.create_histogram(
    "usda.lookup.duration",
    unit="s",
    description="Duration of a USDA FoodData Central lookup, in seconds.",
)


def _metrics_endpoint(base_url: str) -> str | None:
    """Build the full OTLP/HTTP metrics endpoint from a configured base URL.

    The exporter treats an explicit ``endpoint`` as the complete signal URL, so the
    ``v1/metrics`` path is appended exactly once here. Returns ``None`` when no base URL is
    configured so the exporter falls back to its own default resolution.
    """
    base = base_url.strip()
    if not base:
        return None
    return f"{base.removesuffix('/')}/{_METRICS_PATH}"


def configure_metrics() -> MeterProvider:
    """Configure the meter provider and periodic OTLP/HTTP metric exporter.

    Returns the provider so the caller can shut it down (flushing pending metrics) when the
    application stops.
    """
    # Imported lazily: app.config imports app.services.usda, which imports this module.
    from app.config import settings

    resource = Resource.create({"service.name": SERVICE_NAME})
    exporter = OTLPMetricExporter(
        endpoint=_metrics_endpoint(settings.otel_exporter_otlp_metrics_endpoint),
        headers=parse_env_headers(settings.otel_exporter_otlp_metrics_headers, liberal=True),
    )
    reader = PeriodicExportingMetricReader(exporter)
    provider = MeterProvider(resource=resource, metric_readers=[reader])

    metrics.set_meter_provider(provider)
    return provider
