from fastapi import FastAPI

from app.tracing import SERVICE_NAME, configure_tracing


def test_configure_tracing_sets_resource_and_instruments_app() -> None:
    app = FastAPI()

    provider = configure_tracing(app)
    try:
        assert provider.resource.attributes["service.name"] == SERVICE_NAME
        assert provider.resource.attributes["service.name"] == "nutrilens-backend"
        assert getattr(app, "_is_instrumented_by_opentelemetry", False) is True
    finally:
        provider.shutdown()
