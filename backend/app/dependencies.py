from functools import lru_cache

from fastapi import HTTPException, status

from app.config import settings
from app.services.agent import FoodVisionAgent
from app.services.analysis import NutritionAnalyzer
from app.services.matching import FoodMatcher
from app.services.usda import USDAClient


@lru_cache
def get_analyzer() -> NutritionAnalyzer:
    """Build (once) the shared analyzer: the LangChain Gemini vision agent."""
    if not settings.google_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vision agent is not configured (set GOOGLE_API_KEY).",
        )

    agent = FoodVisionAgent.create(
        model_name=settings.gemini_model,
        api_key=settings.google_api_key,
    )
    return NutritionAnalyzer(agent)


@lru_cache
def get_matcher() -> FoodMatcher:
    """Build (once) the shared USDA matcher used by the ingredient lookup endpoint."""
    if not settings.usda_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="USDA lookup is not configured (set USDA_API_KEY).",
        )

    client = USDAClient(api_key=settings.usda_api_key, base_url=settings.usda_base_url)
    return FoodMatcher(client, min_score=settings.match_min_score)
