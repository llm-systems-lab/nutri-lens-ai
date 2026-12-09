from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from app.services.usda import AMBIGUOUS_MARGIN, MIN_MATCH_SCORE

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
    # and structured output -- gemini-2.5-flash supports all three.
    gemini_model: str = "gemini-2.5-flash"
    google_api_key: str = ""

    # USDA FoodData Central.
    usda_api_key: str = ""
    usda_base_url: str = "https://api.nal.usda.gov/fdc/v1"

    # USDA matching acceptance thresholds (see app/services/usda.py). A candidate must reach
    # match_min_score to be auto-selected and lead the runner-up by match_ambiguous_margin.
    match_min_score: float = MIN_MATCH_SCORE
    match_ambiguous_margin: float = AMBIGUOUS_MARGIN

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
