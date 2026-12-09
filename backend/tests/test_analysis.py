from app.schemas import AgentOutput, NutritionValues
from app.services.analysis import NutritionAnalyzer
from app.services.usda import FoodMatch


class StubAgent:
    def __init__(self, output: AgentOutput, matches: dict[int, FoodMatch]) -> None:
        self._output = output
        self._matches = matches

    def identify(self, _image: bytes, _content_type: str) -> AgentOutput:
        return self._output

    def match(self, fdc_id: int | None) -> FoodMatch | None:
        if fdc_id is None:
            return None
        return self._matches.get(fdc_id)


def _output() -> AgentOutput:
    return AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Chicken salad",
                    "ingredients": [
                        {
                            "name": "chicken breast",
                            "estimated_weight_g": 150,
                            "confidence": 0.9,
                            "matched_fdc_id": 171477,
                        },
                        {
                            "name": "lettuce",
                            "estimated_weight_g": 50,
                            "confidence": 0.4,
                            "matched_fdc_id": None,
                        },
                    ],
                }
            ]
        }
    )


def _analyzer() -> NutritionAnalyzer:
    matches = {
        171477: FoodMatch(
            fdc_id=171477,
            description="Chicken breast, roasted",
            nutrition_per_100g=NutritionValues(
                calories=165.0, protein_g=31.0, carbs_g=0.0, fat_g=3.6
            ),
        )
    }
    return NutritionAnalyzer(StubAgent(_output(), matches))


def test_analyzer_scales_nutrition_deterministically() -> None:
    result = _analyzer().analyze(image=b"x", content_type="image/jpeg", filename="meal.jpg")

    assert result.filename == "meal.jpg"
    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.matched_description == "Chicken breast, roasted"
    assert ingredient.nutrition_per_100g.calories == 165.0
    assert ingredient.nutrition is not None
    assert ingredient.nutrition.calories == 247.5
    assert ingredient.nutrition.protein_g == 46.5
    assert ingredient.nutrition.fat_g == 5.4


def test_analyzer_leaves_unmatched_ingredient_without_nutrition() -> None:
    result = _analyzer().analyze(image=b"x", content_type="image/jpeg", filename="meal.jpg")

    unmatched = result.dishes[0].ingredients[1]
    assert unmatched.matched_fdc_id is None
    assert unmatched.matched_description is None
    assert unmatched.nutrition is None
    assert unmatched.nutrition_per_100g is None


def test_analyzer_totals_ignore_unmatched_and_match_dish_sum() -> None:
    result = _analyzer().analyze(image=b"x", content_type="image/jpeg", filename="meal.jpg")

    assert result.dishes[0].nutrition.calories == 247.5
    assert result.nutrition == result.dishes[0].nutrition
