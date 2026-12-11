from typing import Any

import pytest

from app.schemas import AgentOutput, FoodState
from app.services.analysis import NutritionAnalyzer
from app.services.errors import NotFoodImageError


class StubVisionAgent:
    """Returns a fixed AgentOutput and records how often it was called."""

    def __init__(self, output: AgentOutput) -> None:
        self._output = output
        self.identify_calls = 0

    def identify(self, _image: bytes, _content_type: str) -> AgentOutput:
        self.identify_calls += 1
        return self._output


def _output(*, is_food_image: bool = True, rejection_reason: str | None = None) -> AgentOutput:
    if not is_food_image:
        return AgentOutput(is_food_image=False, rejection_reason=rejection_reason, dishes=[])
    return AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Chicken salad",
                    "ingredients": [
                        {
                            "name": "chicken breast",
                            "food_state": "cooked",
                            "estimated_weight_g": 150,
                            "identification_confidence": 0.95,
                            "portion_confidence": 0.4,
                            "nutrition_per_100g": {
                                "calories": 165,
                                "protein_g": 31,
                                "carbs_g": 0,
                                "fat_g": 3.6,
                            },
                        },
                        {
                            "name": "lettuce",
                            "food_state": "raw",
                            "estimated_weight_g": 50,
                            "identification_confidence": 0.7,
                            "portion_confidence": 0.25,
                        },
                    ],
                }
            ]
        }
    )


def _analyze(output: AgentOutput) -> Any:
    analyzer = NutritionAnalyzer(StubVisionAgent(output))
    return analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")


def test_analyze_maps_dishes_and_ingredients() -> None:
    result = _analyze(_output())

    assert result.filename == "meal.png"
    assert result.content_type == "image/png"
    assert [dish.name for dish in result.dishes] == ["Chicken salad"]
    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.name == "chicken breast"
    assert ingredient.food_state is FoodState.COOKED
    assert ingredient.estimated_weight_g == 150
    assert ingredient.identification_confidence == 0.95
    assert ingredient.portion_confidence == 0.4


def test_deprecated_confidence_aliases_identification_confidence() -> None:
    result = _analyze(_output())

    for ingredient in result.dishes[0].ingredients:
        assert ingredient.confidence == ingredient.identification_confidence


def test_analyze_preserves_the_agents_nutrition_estimate() -> None:
    # The initial analysis keeps the vision agent's own nutrition estimate, attributed to it.
    result = _analyze(_output())

    estimated = result.dishes[0].ingredients[0]
    assert estimated.nutrition_per_100g is not None
    assert estimated.nutrition_per_100g.calories == 165
    assert estimated.nutrition_per_100g.protein_g == 31
    assert estimated.nutrition_source == "Gemini estimate"


def test_analyze_leaves_nutrition_source_empty_without_an_estimate() -> None:
    result = _analyze(_output())

    # The second ingredient had no estimate, so nothing is invented for it.
    without_estimate = result.dishes[0].ingredients[1]
    assert without_estimate.nutrition_per_100g is None
    assert without_estimate.nutrition_source is None


def test_non_food_image_is_rejected() -> None:
    agent = StubVisionAgent(_output(is_food_image=False, rejection_reason="No food here"))
    analyzer = NutritionAnalyzer(agent)

    with pytest.raises(NotFoodImageError) as excinfo:
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert "No food here" in str(excinfo.value)
    # Rejection is decided solely by the vision agent.
    assert agent.identify_calls == 1


def test_rejected_image_without_reason_uses_friendly_default() -> None:
    analyzer = NutritionAnalyzer(
        StubVisionAgent(_output(is_food_image=False, rejection_reason=None))
    )

    with pytest.raises(NotFoodImageError) as excinfo:
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert "food photo" in str(excinfo.value)


def test_identify_is_called_once_per_analysis() -> None:
    agent = StubVisionAgent(_output())

    NutritionAnalyzer(agent).analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert agent.identify_calls == 1
