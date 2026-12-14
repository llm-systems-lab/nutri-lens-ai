"""OpenTelemetry log export setup for the FastAPI backend.

Standard-library logging records are exported over OTLP/HTTP to Better Stack using the
endpoint and headers configured in ``backend/.env``. Trace correlation is preserved: the
``LoggingHandler`` reads the active span context, so exported records carry the current
``trace_id``/``span_id``. The handler is attached once to the root logger, and only the
application's own loggers are raised to INFO, so third-party libraries cannot flood the
export and no record is emitted twice.
"""

import logging

from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.util.re import parse_env_headers

SERVICE_NAME = "nutrilens-backend"
_LOGS_PATH = "v1/logs"
_APP_LOGGER = "app"


def _logs_endpoint(base_url: str) -> str | None:
    """Build the full OTLP/HTTP logs endpoint from a configured base URL.

    The exporter treats an explicit ``endpoint`` as the complete signal URL, so the
    ``v1/logs`` path is appended exactly once here. Returns ``None`` when no base URL is
    configured so the exporter falls back to its own default resolution.
    """
    base = base_url.strip()
    if not base:
        return None
    return f"{base.removesuffix('/')}/{_LOGS_PATH}"


def configure_logging() -> LoggerProvider:
    """Configure the logger provider, batch processor, OTLP exporter, and LoggingHandler.

    Returns the provider so the caller can shut it down (flushing pending logs) when the
    application stops.
    """
    # Imported lazily: app.config imports app.services.usda, which imports this module.
    from app.config import settings

    resource = Resource.create({"service.name": SERVICE_NAME})
    exporter = OTLPLogExporter(
        endpoint=_logs_endpoint(settings.otel_exporter_otlp_logs_endpoint),
        headers=parse_env_headers(settings.otel_exporter_otlp_logs_headers, liberal=True),
    )
    provider = LoggerProvider(resource=resource)
    provider.add_log_record_processor(BatchLogRecordProcessor(exporter))

    root = logging.getLogger()
    if not any(isinstance(handler, LoggingHandler) for handler in root.handlers):
        root.addHandler(LoggingHandler(level=logging.NOTSET, logger_provider=provider))

    # Enable INFO-level records for the application's own loggers only, so the structured
    # success/failure events are exported without raising the global (third-party) level.
    logging.getLogger(_APP_LOGGER).setLevel(logging.INFO)

    return provider
