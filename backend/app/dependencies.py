from functools import lru_cache

from fastapi import HTTPException, status

from app.config import settings
from app.services.agent import FoodVisionAgent
from app.services.analysis import NutritionAnalyzer
from app.services.usda import USDAClient


@lru_cache
def get_analyzer() -> NutritionAnalyzer:
    """Build (once) the shared analyzer: USDA client + LangChain vision agent."""
    if not settings.google_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vision agent is not configured (set GOOGLE_API_KEY).",
        )

    usda_client = USDAClient(api_key=settings.usda_api_key, base_url=settings.usda_base_url)
    agent = FoodVisionAgent.create(
        usda_client=usda_client,
        model_name=settings.gemini_model,
        api_key=settings.google_api_key,
        min_score=settings.match_min_score,
        ambiguous_margin=settings.match_ambiguous_margin,
    )
    return NutritionAnalyzer(agent)
