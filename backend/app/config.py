from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.services.usda import MIN_MATCH_SCORE

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "nutri-lens-backend"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173"

    # Vision agent (Gemini via LangChain). Model must support image input, tool calling,
    # and structured output -- gemini-3.5-flash-lite supports all three.
    gemini_model: str = "gemini-3.5-flash-lite"
    google_api_key: str = ""

    # USDA FoodData Central.
    usda_api_key: str = ""
    usda_base_url: str = "https://api.nal.usda.gov/fdc/v1"

    # USDA matching acceptance threshold (see app/services/usda.py). A candidate must reach
    # match_min_score to be selected for an ingredient; otherwise it is reported unmatched.
    match_min_score: float = MIN_MATCH_SCORE

    # OpenTelemetry tracing (OTLP/HTTP). The endpoint is a base URL; the exporter appends
    # the traces signal path. Empty values fall back to the SDK defaults.
    otel_exporter_otlp_endpoint: str = "http://localhost:4318"
    # Comma-separated `key=value` header list sent with each export request (e.g. auth tokens).
    otel_exporter_otlp_headers: str = ""

    # OpenTelemetry metrics (OTLP/HTTP). The endpoint is a base URL; the exporter appends
    # the metrics signal path. Empty values fall back to the SDK defaults.
    otel_exporter_otlp_metrics_endpoint: str = "http://localhost:4318"
    otel_exporter_otlp_metrics_headers: str = ""

    # OpenTelemetry logs (OTLP/HTTP). The endpoint is a base URL; the exporter appends the
    # logs signal path. Reuses the metrics source credentials by default.
    otel_exporter_otlp_logs_endpoint: str = "http://localhost:4318"
    otel_exporter_otlp_logs_headers: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
