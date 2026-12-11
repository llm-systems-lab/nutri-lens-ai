from typing import Any

import pytest

from app.schemas import AgentOutput, MatchStatus, NutritionValues
from app.services.analysis import NutritionAnalyzer
from app.services.errors import NotFoodImageError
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
        self.retrieve_calls = 0
        self.identify_calls = 0
        self.last_ingredients: list[Any] = []
        self.last_image: bytes | None = None
        self.last_content_type: str | None = None

    def identify(self, _image: bytes, _content_type: str) -> AgentOutput:
        self.identify_calls += 1
        return self._output

    def retrieve(self, name: str, state: str | None = None) -> list[FoodMatch]:
        self.retrieve_calls += 1
        return self._matcher.retrieve(name, state)

    def decide_from_candidates(
        self, name: str, state: str | None, candidates: list[FoodMatch]
    ) -> Any:
        return self._matcher.decide_from_candidates(name, state, candidates)

    def select_candidates(
        self,
        dish_name: str,
        ingredients: list[Any],
        *,
        image: bytes | None = None,
        content_type: str | None = None,
    ) -> DishSelection | None:
        self.select_calls += 1
        self.last_ingredients = ingredients
        self.last_image = image
        self.last_content_type = content_type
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


def test_llm_cannot_override_with_worse_candidate() -> None:
    # "roasted potato" must not be matched to "Potato flour" when a plain cooked potato is a
    # better deterministic candidate: the LLM pick is overridden by the deterministic decision.
    responses = {
        "roasted potato": [
            _food(168446, "Potato flour"),
            _food(11362, "Potato, flesh and skin, cooked, baked"),
        ]
    }
    result = _analyze(
        _single_dish("roasted potato", "cooked"),
        responses,
        selection=_selection([(0, 168446)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11362
    assert ingredient.matched_description == "Potato, flesh and skin, cooked, baked"


def test_llm_selection_of_deterministic_best_is_preserved() -> None:
    result = _analyze(
        _single_dish("pasta", "cooked"),
        {"pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked, enriched")]},
        selection=_selection([(0, 11)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11


def test_ambiguous_decision_is_preserved_without_llm_selection() -> None:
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
    assert ingredient.nutrition is None


def test_unmatched_is_not_forced_when_best_is_below_threshold() -> None:
    # A single candidate below MIN_MATCH_SCORE must stay unmatched even if the LLM selects it.
    result = _analyze(
        _single_dish("potato", "unknown"),
        {"potato": [_food(500, "Flour, wheat, white")]},
        selection=_selection([(0, 500)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.UNMATCHED
    assert ingredient.matched_fdc_id is None
    assert ingredient.nutrition is None


def test_roasted_potato_llm_selection_of_regular_potato_is_preserved() -> None:
    # The LLM's semantic choice (a regular potato) is kept over "Potato flour".
    responses = {
        "roasted potato": [
            _food(168446, "Potato flour"),
            _food(11362, "Potato, flesh and skin, cooked, baked"),
        ]
    }
    result = _analyze(
        _single_dish("roasted potato", "cooked"),
        responses,
        selection=_selection([(0, 11362)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11362
    assert ingredient.matched_description == "Potato, flesh and skin, cooked, baked"


def test_roasted_potato_selection_resolves_tied_candidates() -> None:
    # "baked" and "boiled" score identically (within AMBIGUOUS_MARGIN), so the deterministic
    # matcher alone would report AMBIGUOUS; the selector's pick breaks the tie.
    responses = {
        "roasted potato": [
            _food(11362, "Potato, flesh and skin, cooked, baked"),
            _food(999, "Potato, flesh and skin, cooked, boiled"),
        ]
    }
    result = _analyze(
        _single_dish("roasted potato", "cooked"),
        responses,
        selection=_selection([(0, 11362)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11362
    assert ingredient.matched_description == "Potato, flesh and skin, cooked, baked"


def test_roasted_potato_resolves_ambiguous_pool_and_rejects_potato_flour() -> None:
    # Regular potatoes tie within AMBIGUOUS_MARGIN, so the deterministic matcher alone would be
    # AMBIGUOUS. The selector's related pick resolves the tie to a regular potato; the rejected
    # "Potato flour" pick is never matched even though it shares the "potato" token.
    responses = {
        "roasted potato": [
            _food(168446, "Potato flour"),
            _food(11362, "Potato, flesh and skin, cooked, baked"),
            _food(999, "Potato, flesh and skin, cooked, boiled"),
        ]
    }
    result = _analyze(
        _single_dish("roasted potato", "cooked"),
        responses,
        selection=_selection([(0, 168446)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11362
    assert ingredient.matched_fdc_id != 168446
    assert ingredient.matched_description != "Potato flour"


def test_ambiguous_pool_stays_ambiguous_for_unrelated_selection() -> None:
    # An unrelated pick (wheat flour) neither resolves the tie nor forces a match.
    responses = {
        "roasted potato": [
            _food(11362, "Potato, flesh and skin, cooked, baked"),
            _food(999, "Potato, flesh and skin, cooked, boiled"),
            _food(200, "Flour, wheat, white"),
        ]
    }
    result = _analyze(
        _single_dish("roasted potato", "cooked"),
        responses,
        selection=_selection([(0, 200)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.AMBIGUOUS
    assert ingredient.matched_fdc_id is None
    assert ingredient.nutrition is None


def test_cooked_sausage_matches_relevant_pork_sausage() -> None:
    # A weak deterministic score must not reject a relevant LLM selection: "Pork sausage" is
    # accepted even though it scores below MIN_MATCH_SCORE on its own.
    responses = {
        "cooked sausage": [_food(174578, "Pork sausage, link/patty, cooked, pan-fried")]
    }
    result = _analyze(
        _single_dish("cooked sausage", "cooked"),
        responses,
        selection=_selection([(0, 174578)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 174578


def test_clearly_unrelated_llm_selection_is_rejected() -> None:
    # "wheat flour" shares no food token with "potato": the pick is rejected and the
    # deterministic fallback (the regular potato) is used instead.
    responses = {
        "cooked potato": [
            _food(11362, "Potato, flesh and skin, cooked, baked"),
            _food(200, "Flour, wheat, white"),
        ]
    }
    result = _analyze(
        _single_dish("cooked potato", "cooked"),
        responses,
        selection=_selection([(0, 200)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.MATCHED
    assert ingredient.matched_fdc_id == 11362


def test_invalid_llm_id_is_not_forced() -> None:
    # An FDC ID outside the retrieved pool is never accepted.
    result = _analyze(
        _single_dish("pasta", "cooked"),
        {"pasta": [_food(10, "Pasta, dry, enriched"), _food(11, "Pasta, cooked, enriched")]},
        selection=_selection([(0, 123456)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.UNMATCHED
    assert ingredient.matched_fdc_id is None
    assert ingredient.nutrition is None


def test_unmatched_when_no_candidates() -> None:
    result = _analyze(
        _single_dish("mystery", "unknown"),
        {},
        selection=_selection([(0, 1)]),
    )

    ingredient = result.dishes[0].ingredients[0]
    assert ingredient.match_status is MatchStatus.UNMATCHED
    assert ingredient.matched_fdc_id is None
    assert ingredient.nutrition is None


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
    # The already-captured photo is forwarded to the single selection call.
    assert agent.last_image == b"x"
    assert agent.last_content_type == "image/png"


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


def _rejection(reason: str | None = "No food here") -> AgentOutput:
    return AgentOutput(is_food_image=False, rejection_reason=reason, dishes=[])


def _run_rejected(output: AgentOutput) -> StubVisionAgent:
    """Analyze a rejected image and return the stub agent for call-count assertions."""
    analyzer, agent = _analyzer(output, {})
    with pytest.raises(NotFoodImageError):
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")
    return agent


def test_prepared_meal_is_accepted() -> None:
    analyzer, agent = _analyzer(
        _single_dish("rice", "cooked"),
        {"rice": [_food(60, "Rice, white, cooked")]},
        selection=_selection([(0, 60)]),
    )
    result = analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert result.dishes[0].ingredients[0].matched_fdc_id == 60
    # A valid image does reach USDA retrieval and the candidate selector.
    assert agent.retrieve_calls == 1
    assert agent.select_calls == 1


def test_raw_chicken_breast_is_accepted() -> None:
    result = _analyze(
        _single_dish("chicken breast", "raw"),
        {"chicken breast": [_food(70, "Chicken, broilers or fryers, breast, raw")]},
        selection=_selection([(0, 70)]),
    )

    assert result.dishes[0].ingredients[0].matched_fdc_id == 70


def test_food_with_person_in_background_is_accepted() -> None:
    # A person in the background must not reject an otherwise valid food image.
    result = _analyze(
        _single_dish("salad", "raw", dish="Salad plate"),
        {"salad": [_food(80, "Salad, green")]},
        selection=_selection([(0, 80)]),
    )

    assert result.dishes[0].name == "Salad plate"
    assert result.dishes[0].ingredients[0].matched_fdc_id == 80


@pytest.mark.parametrize(
    "reason",
    [
        "This looks like a live chicken, not food.",
        "No identifiable food (dog).",
        "No identifiable food (cat).",
        "This appears to be a car.",
        "This appears to be a landscape.",
        "The image is empty.",
    ],
)
def test_non_food_images_are_rejected(reason: str) -> None:
    agent = _run_rejected(_rejection(reason))

    # Rejected images must never reach USDA retrieval or the candidate selector.
    assert agent.identify_calls == 1
    assert agent.retrieve_calls == 0
    assert agent.select_calls == 0


def test_rejected_image_raises_with_the_model_reason() -> None:
    analyzer, _ = _analyzer(_rejection("This looks like a live chicken."), {})

    with pytest.raises(NotFoodImageError) as excinfo:
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert "chicken" in str(excinfo.value)


def test_rejected_image_without_reason_uses_friendly_default() -> None:
    analyzer, _ = _analyzer(_rejection(None), {})

    with pytest.raises(NotFoodImageError) as excinfo:
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    assert "food photo" in str(excinfo.value)
