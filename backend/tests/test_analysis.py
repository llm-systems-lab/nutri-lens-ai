from typing import Any

from app.schemas import AgentOutput, MatchStatus, NutritionValues
from app.services.analysis import NutritionAnalyzer
from app.services.matching import FoodMatcher
from app.services.selection import DishSelection
from app.services.usda import FoodMatch


def _food(fdc_id: int, description: str, calories: float = 100.0) -> FoodMatch:
    return FoodMatch(
        fdc_id=fdc_id,
        description=description,
        data_type="SR Legacy",
        nutrition_per_100g=NutritionValues(
            calories=calories, protein_g=1.0, carbs_g=2.0, fat_g=3.0
        ),
    )


class FakeClient:
    def __init__(self, responses: dict[str, list[FoodMatch]]) -> None:
        self._responses = responses

    def search(self, query: str, *, state: str = "unknown", limit: int = 5) -> list[FoodMatch]:
        return self._responses.get(query, [])


class StubVisionAgent:
    """Facade over a real FoodMatcher with a controllable (fake) LLM selection stage."""

    def __init__(
        self,
        *,
        output: AgentOutput,
        matcher: FoodMatcher,
        selection: DishSelection | None = None,
        selection_error: Exception | None = None,
    ) -> None:
        self._output = output
        self._matcher = matcher
        self._selection = selection
        self._selection_error = selection_error
        self.select_calls = 0
        self.last_ingredients: list[Any] = []

    def identify(self, _image: bytes, _content_type: str) -> AgentOutput:
        return self._output

    def retrieve(self, name: str, state: str | None = None) -> list[FoodMatch]:
        return self._matcher.retrieve(name, state)

    def decide_from_candidates(
        self, name: str, state: str | None, candidates: list[FoodMatch]
    ) -> Any:
        return self._matcher.decide_from_candidates(name, state, candidates)

    def select_candidates(self, dish_name: str, ingredients: list[Any]) -> DishSelection | None:
        self.select_calls += 1
        self.last_ingredients = ingredients
        if self._selection_error is not None:
            raise self._selection_error
        return self._selection


def _single_dish(name: str, state: str, weight: float = 100.0, dish: str = "Dish") -> AgentOutput:
    return AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": dish,
                    "ingredients": [
                        {
                            "name": name,
                            "food_state": state,
                            "estimated_weight_g": weight,
                            "identification_confidence": 0.9,
                            "portion_confidence": 0.4,
                        }
                    ],
                }
            ]
        }
    )


def _selection(pairs: list[tuple[int, int | None]]) -> DishSelection:
    return DishSelection.model_validate(
        {
            "selections": [
                {"ingredient_index": index, "selected_fdc_id": fdc_id}
                for index, fdc_id in pairs
            ]
        }
    )


def _analyzer(
    output: AgentOutput,
    responses: dict[str, list[FoodMatch]],
    *,
    selection: DishSelection | None = None,
    selection_error: Exception | None = None,
) -> tuple[NutritionAnalyzer, StubVisionAgent]:
    matcher = FoodMatcher(FakeClient(responses))
    agent = StubVisionAgent(
        output=output, matcher=matcher, selection=selection, selection_error=selection_error
    )
    return NutritionAnalyzer(agent), agent


def _analyze(
    output: AgentOutput,
    responses: dict[str, list[FoodMatch]],
    *,
    selection: DishSelection | None = None,
    selection_error: Exception | None = None,
) -> Any:
    analyzer, _ = _analyzer(
        output, responses, selection=selection, selection_error=selection_error
    )
    return analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")


def test_llm_selects_cooked_pasta() -> None:
    result = _analyze(
        _single_dish("pasta", "cooked"),
        {"pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked, enriched")]},
        selection=_selection([(0, 11)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11
    assert ingredient.matched_description == "Pasta, cooked, enriched"
    assert ingredient.nutrition is not None
    assert ingredient.nutrition.calories == 100.0


def test_llm_selects_cooked_beef() -> None:
    result = _analyze(
        _single_dish("beef", "cooked"),
        {
            "beef": [
                _food(20, "Beef, ground, raw"),
                _food(21, "Beef, ground, cooked, pan-browned"),
            ]
        },
        selection=_selection([(0, 21)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 21


def test_llm_selects_tomato_sauce_over_composite() -> None:
    result = _analyze(
        _single_dish("tomato sauce", "unknown"),
        {
            "tomato sauce": [
                _food(30, "Beans, baked, canned, with pork and tomato sauce"),
                _food(31, "Sauce, tomato, canned"),
            ]
        },
        selection=_selection([(0, 31)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 31


def test_llm_selects_parmesan_form_using_dish_context() -> None:
    result = _analyze(
        _single_dish("parmesan", "unknown", dish="Pasta"),
        {
            "parmesan": [
                _food(40, "Cheese, parmesan, grated"),
                _food(41, "Cheese, parmesan, hard"),
            ]
        },
        selection=_selection([(0, 40)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 40


def test_invalid_llm_id_is_rejected_and_not_forced() -> None:
    result = _analyze(
        _single_dish("pasta", "cooked"),
        {"pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked, enriched")]},
        selection=_selection([(0, 999)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.UNMATCHED
    assert ingredient.matched_fdc_id is None
    assert ingredient.nutrition is None


def test_llm_null_selection_keeps_ambiguity() -> None:
    result = _analyze(
        _single_dish("parmesan", "unknown"),
        {
            "parmesan": [
                _food(40, "Cheese, parmesan, grated"),
                _food(41, "Cheese, parmesan, hard"),
            ]
        },
        selection=_selection([(0, None)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.AMBIGUOUS
    assert ingredient.matched_fdc_id is None


def test_llm_failure_falls_back_to_deterministic_matching() -> None:
    result = _analyze(
        _single_dish("pasta", "cooked"),
        {"pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked, enriched")]},
        selection_error=RuntimeError("llm down"),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11


def test_selection_is_one_call_per_dish_with_all_ingredients() -> None:
    output = AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Dinner",
                    "ingredients": [
                        {
                            "name": "pasta",
                            "food_state": "cooked",
                            "estimated_weight_g": 100,
                            "identification_confidence": 0.9,
                            "portion_confidence": 0.4,
                        },
                        {
                            "name": "beef",
                            "food_state": "cooked",
                            "estimated_weight_g": 80,
                            "identification_confidence": 0.8,
                            "portion_confidence": 0.3,
                        },
                    ],
                }
            ]
        }
    )
    responses = {
        "pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked, enriched")],
        "beef": [_food(20, "Beef, ground, raw"), _food(21, "Beef, ground, cooked")],
    }
    analyzer, agent = _analyzer(
        output, responses, selection=_selection([(0, 11), (1, 21)])
    )

    analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert agent.select_calls == 1
    assert [item.index for item in agent.last_ingredients] == [0, 1]
    assert [item.name for item in agent.last_ingredients] == ["pasta", "beef"]
    assert [item.estimated_weight_g for item in agent.last_ingredients] == [100, 80]


def test_matched_but_incomplete_nutrition_is_partial() -> None:
    output = _single_dish("sauce", "unknown")
    responses = {
        "sauce": [
            FoodMatch(fdc_id=50, description="Sauce, unspecified", data_type="Foundation")
        ]
    }
    result = _analyze(output, responses, selection=_selection([(0, 50)]))

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 50
    assert ingredient.nutrition is None
    assert result.dishes[0].is_partial is True
    assert result.dishes[0].missing_ingredients == ["sauce"]


def test_unmatched_ingredient_reported_as_missing() -> None:
    output = AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Plate",
                    "ingredients": [
                        {
                            "name": "pasta",
                            "food_state": "cooked",
                            "estimated_weight_g": 100,
                            "identification_confidence": 0.9,
                            "portion_confidence": 0.4,
                        },
                        {
                            "name": "mystery",
                            "food_state": "unknown",
                            "estimated_weight_g": 50,
                            "identification_confidence": 0.3,
                            "portion_confidence": 0.2,
                        },
                    ],
                }
            ]
        }
    )
    responses = {"pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked")]}
    result = _analyze(output, responses, selection=_selection([(0, 11)]))

    dish = result.dishes[0]
    assert dish.ingredients[0].matched_fdc_id == 11
    assert dish.ingredients[1].match_status is MatchStatus.UNMATCHED
    assert dish.is_partial is True
    assert dish.missing_ingredients == ["mystery"]
    assert result.is_partial is True
