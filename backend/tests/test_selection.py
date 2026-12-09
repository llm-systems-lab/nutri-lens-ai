import json
from typing import Any

import pytest

from app.schemas import FoodState, NutritionValues
from app.services.errors import SelectionError
from app.services.selection import (
    CandidateOption,
    CandidateSelector,
    DishSelection,
    IngredientCandidates,
)


def _ingredient(index: int = 0) -> IngredientCandidates:
    return IngredientCandidates(
        index=index,
        name="pasta",
        food_state=FoodState.COOKED,
        estimated_weight_g=100.0,
        candidates=[
            CandidateOption(
                fdc_id=11,
                description="Pasta, cooked, enriched",
                data_type="SR Legacy",
                nutrition_per_100g=NutritionValues(
                    calories=100.0, protein_g=1.0, carbs_g=2.0, fat_g=3.0
                ),
            )
        ],
    )


def _selection() -> DishSelection:
    return DishSelection.model_validate(
        {"selections": [{"ingredient_index": 0, "selected_fdc_id": 11}]}
    )


class FakeRunnable:
    def __init__(self, state: Any) -> None:
        self._state = state
        self.last_input: Any = None

    def invoke(self, payload: Any) -> Any:
        if isinstance(self._state, Exception):
            raise self._state
        self.last_input = payload
        return self._state


def test_select_builds_context_payload_and_parses_output() -> None:
    expected = _selection()
    runnable = FakeRunnable({"structured_response": expected})
    selector = CandidateSelector(runnable)

    result = selector.select("Dinner", [_ingredient()])

    assert result == expected
    message = runnable.last_input["messages"][0]
    payload = json.loads(message.content[0]["text"])
    assert payload["dish"] == "Dinner"
    candidate_ingredient = payload["ingredients"][0]
    assert candidate_ingredient["name"] == "pasta"
    assert candidate_ingredient["food_state"] == "cooked"
    assert candidate_ingredient["estimated_weight_g"] == 100.0
    candidate = candidate_ingredient["candidates"][0]
    assert candidate["fdc_id"] == 11
    assert candidate["description"] == "Pasta, cooked, enriched"
    assert candidate["data_type"] == "SR Legacy"
    assert candidate["nutrition_per_100g"]["calories"] == 100.0


def test_select_accepts_dict_structured_output() -> None:
    runnable = FakeRunnable(
        {"structured_response": {"selections": [{"ingredient_index": 0, "selected_fdc_id": None}]}}
    )
    result = CandidateSelector(runnable).select("Dinner", [_ingredient()])

    assert isinstance(result, DishSelection)
    assert result.selections[0].selected_fdc_id is None


def test_select_raises_when_no_structured_output() -> None:
    with pytest.raises(SelectionError):
        CandidateSelector(FakeRunnable({"messages": []})).select("Dinner", [_ingredient()])


def test_select_raises_when_runnable_fails() -> None:
    with pytest.raises(SelectionError):
        CandidateSelector(FakeRunnable(RuntimeError("model down"))).select(
            "Dinner", [_ingredient()]
        )
