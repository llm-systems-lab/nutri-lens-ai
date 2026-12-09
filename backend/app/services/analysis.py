from app.schemas import (
    AgentOutput,
    AnalysisResult,
    AnalyzedDish,
    AnalyzedIngredient,
    NutritionValues,
    RecognizedDish,
    RecognizedIngredient,
)
from app.services.agent import FoodVisionAgent


def _scale(nutrition: NutritionValues, grams: float) -> NutritionValues:
    """Scale per-100 g nutrition to an ingredient's weight. Deterministic, no LLM involved."""
    factor = grams / 100.0
    return NutritionValues(
        calories=round(nutrition.calories * factor, 2),
        protein_g=round(nutrition.protein_g * factor, 2),
        carbs_g=round(nutrition.carbs_g * factor, 2),
        fat_g=round(nutrition.fat_g * factor, 2),
    )


def _zero() -> NutritionValues:
    return NutritionValues(calories=0.0, protein_g=0.0, carbs_g=0.0, fat_g=0.0)


def _add(left: NutritionValues, right: NutritionValues) -> NutritionValues:
    return NutritionValues(
        calories=round(left.calories + right.calories, 2),
        protein_g=round(left.protein_g + right.protein_g, 2),
        carbs_g=round(left.carbs_g + right.carbs_g, 2),
        fat_g=round(left.fat_g + right.fat_g, 2),
    )


class NutritionAnalyzer:
    """Turns a food photo into a nutrition breakdown using a vision agent plus USDA data.

    The agent only recognizes dishes/ingredients and picks USDA matches. All calorie and
    macro arithmetic happens here in Python.
    """

    def __init__(self, agent: FoodVisionAgent) -> None:
        self._agent = agent

    def analyze(self, *, image: bytes, content_type: str, filename: str) -> AnalysisResult:
        output: AgentOutput = self._agent.identify(image, content_type)
        dishes = [self._build_dish(dish) for dish in output.dishes]

        total = _zero()
        for dish in dishes:
            total = _add(total, dish.nutrition)

        return AnalysisResult(
            filename=filename,
            content_type=content_type,
            dishes=dishes,
            nutrition=total,
        )

    def _build_dish(self, dish: RecognizedDish) -> AnalyzedDish:
        ingredients = [self._build_ingredient(item) for item in dish.ingredients]
        total = _zero()
        for ingredient in ingredients:
            if ingredient.nutrition is not None:
                total = _add(total, ingredient.nutrition)
        return AnalyzedDish(name=dish.name, ingredients=ingredients, nutrition=total)

    def _build_ingredient(self, ingredient: RecognizedIngredient) -> AnalyzedIngredient:
        match = self._agent.match(ingredient.matched_fdc_id)
        if match is None:
            return AnalyzedIngredient(
                name=ingredient.name,
                estimated_weight_g=ingredient.estimated_weight_g,
                confidence=ingredient.confidence,
                matched_fdc_id=ingredient.matched_fdc_id,
            )
        return AnalyzedIngredient(
            name=ingredient.name,
            estimated_weight_g=ingredient.estimated_weight_g,
            confidence=ingredient.confidence,
            matched_fdc_id=match.fdc_id,
            matched_description=match.description,
            nutrition_per_100g=match.nutrition_per_100g,
            nutrition=_scale(match.nutrition_per_100g, ingredient.estimated_weight_g),
        )
