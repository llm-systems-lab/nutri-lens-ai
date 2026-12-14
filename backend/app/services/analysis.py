import logging
import time

from app import metrics
from app.schemas import (
    AgentOutput,
    AnalysisResult,
    AnalyzedDish,
    AnalyzedIngredient,
)
from app.services.agent import FoodVisionAgent
from app.services.errors import NotFoodImageError

logger = logging.getLogger(__name__)

# Used when the model rejects an image but does not supply a reason.
DEFAULT_REJECTION_REASON = (
    "This doesn't look like a food photo. Please upload a photo of a meal, ingredients, or "
    "packaged food."
)

# Marks nutrition that came from the vision agent's own estimate rather than a USDA match.
GEMINI_NUTRITION_SOURCE = "Gemini estimate"


class NutritionAnalyzer:
    """Turns a food photo into the vision agent's complete initial analysis.

    The vision agent returns its best estimates: dish and ingredient names, preparation state,
    rough weights, confidences, and its own nutrition estimate per 100 g. This preserves everything
    the agent can determine and treats it all as an estimate, never a guaranteed fact. No USDA
    lookup happens here — matching is triggered later by the user (add/rename), and calories and
    macros are computed deterministically in the browser from the confirmed weights and per-100 g
    nutrition.
    """

    def __init__(self, agent: FoodVisionAgent) -> None:
        self._agent = agent

    def analyze(self, *, image: bytes, content_type: str, filename: str) -> AnalysisResult:
        metrics.analysis_requests.add(1)
        start = time.perf_counter()
        try:
            output: AgentOutput = self._agent.identify(image, content_type)

            # Stop immediately for non-food images: nothing to review.
            if not output.is_food_image:
                reason = (output.rejection_reason or "").strip() or DEFAULT_REJECTION_REASON
                raise NotFoodImageError(reason)

            dishes = [
                AnalyzedDish(
                    name=dish.name,
                    ingredients=[self._build_ingredient(item) for item in dish.ingredients],
                )
                for dish in output.dishes
            ]

            logger.info(
                "analysis succeeded",
                extra={"event": "analysis.success", "analysis.dish.count": len(dishes)},
            )
            return AnalysisResult(filename=filename, content_type=content_type, dishes=dishes)
        except Exception as exc:
            metrics.analysis_errors.add(1, {"error.type": type(exc).__name__})
            logger.error(
                "analysis failed",
                extra={"event": "analysis.failure", "error.type": type(exc).__name__},
            )
            raise
        finally:
            metrics.analysis_duration.record(time.perf_counter() - start)

    @staticmethod
    def _build_ingredient(ingredient) -> AnalyzedIngredient:
        return AnalyzedIngredient(
            name=ingredient.name,
            food_state=ingredient.food_state,
            estimated_weight_g=ingredient.estimated_weight_g,
            identification_confidence=ingredient.identification_confidence,
            portion_confidence=ingredient.portion_confidence,
            confidence=ingredient.identification_confidence,
            nutrition_per_100g=ingredient.nutrition_per_100g,
            nutrition_source=(
                GEMINI_NUTRITION_SOURCE if ingredient.nutrition_per_100g is not None else None
            ),
        )
