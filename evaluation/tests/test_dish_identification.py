"""Regression tests for the Promptfoo dish/ingredient identification assertions.

Covers the Nutrition5k metadata case where dish-level ground truth is unavailable: dish
identification must be skipped rather than scoring returned dish names against ingredient labels,
and the two channels must stay strictly separate.
"""

from __future__ import annotations

import json
from typing import Any

from nutrition5k import _expected_names, get_assert_dishes, get_assert_ingredients


def _output(dishes: list[dict[str, Any]]) -> str:
    return json.dumps(
        {"filename": "meal.jpg", "content_type": "image/jpeg", "dishes": dishes}, indent=None
    )


def _dish(name: str, ingredients: list[str]) -> dict[str, Any]:
    return {
        "name": name,
        "ingredients": [{"name": ingredient, "estimated_weight_g": 100} for ingredient in ingredients],
    }


def _vars(**kwargs: str) -> dict[str, Any]:
    return {"vars": kwargs, "config": {}}


# --- expected-name parsing ---------------------------------------------------------------


def test_expected_names_treats_missing_and_blank_as_no_ground_truth() -> None:
    assert _expected_names({}, "expected_dishes") == []
    assert _expected_names({"expected_dishes": ""}, "expected_dishes") == []
    assert _expected_names({"expected_dishes": ";"}, "expected_dishes") == []


def test_expected_names_reads_semicolon_list_and_tolerates_legacy_grams() -> None:
    assert _expected_names({"expected_dishes": "a; b "}, "expected_dishes") == ["a", "b"]
    legacy = {"expected_ingredients": "onions:39.0;fish:12"}
    assert _expected_names(legacy, "expected_ingredients") == ["onions", "fish"]


# --- dish identification: skip when there is no dish-level ground truth ------------------


def test_dish_check_is_skipped_when_expected_dishes_absent() -> None:
    output = _output([_dish("mixed vegetables", ["onion", "tomato", "cauliflower"])])

    result = get_assert_dishes(output, _vars(expected_ingredients="onions;tomato;cauliflower"))

    assert result["pass"] is True
    assert result["score"] == 0.0
    assert "SKIPPED" in result["reason"]


def test_dish_check_is_skipped_when_expected_dishes_empty() -> None:
    output = _output([_dish("mixed vegetables", ["onion", "tomato"])])

    result = get_assert_dishes(output, _vars(expected_dishes="", expected_ingredients="onions"))

    assert result["pass"] is True
    assert "SKIPPED" in result["reason"]


def test_dish_check_does_not_treat_ingredients_as_expected_dishes() -> None:
    # The regression: ingredient labels are present and match the returned dish content exactly,
    # yet the dish check must skip (never score dishes against ingredient labels).
    output = _output([_dish("lunch plate", ["eggplant", "caesar salad", "fish"])])

    result = get_assert_dishes(
        output, _vars(expected_ingredients="eggplant;caesar salad;fish")
    )

    assert result["pass"] is True
    assert "SKIPPED" in result["reason"]


# --- dish identification: evaluated against genuine dish-level ground truth ----------------


def test_dish_check_passes_with_genuine_dish_truth() -> None:
    output = _output([_dish("caesar salad", ["lettuce"]), _dish("grilled fish", ["fish"])])

    result = get_assert_dishes(
        output,
        _vars(expected_dishes="caesar salad;grilled fish", expected_ingredients="lettuce;fish"),
    )

    assert result["pass"] is True
    assert result["score"] > 0


def test_dish_check_compares_against_dish_names_not_ingredient_names() -> None:
    # A genuine dish label that only appears as an ingredient must not satisfy the dish check.
    output = _output([_dish("lunch plate", ["caesar salad"])])

    result = get_assert_dishes(
        output,
        _vars(expected_dishes="caesar salad", expected_ingredients="caesar salad"),
    )

    assert result["pass"] is False
    assert "dish identification" in result["reason"]


# --- ingredient identification: independent and unchanged ---------------------------------


def test_ingredient_check_still_fails_without_ground_truth() -> None:
    # Skipping must apply to dishes only; missing ingredient ground truth remains a failure.
    output = _output([_dish("caesar salad", ["lettuce"])])

    result = get_assert_ingredients(output, _vars(expected_dishes="caesar salad"))

    assert result["pass"] is False
    assert "no expected ingredient identification" in result["reason"]


def test_ingredient_check_uses_ingredient_names_not_dish_names() -> None:
    output = _output([_dish("eggplant", ["olive oil"])])

    result = get_assert_ingredients(output, _vars(expected_ingredients="eggplant"))

    assert result["pass"] is False
    assert "olive oil" in result["reason"]


def test_channels_are_evaluated_separately() -> None:
    # Same response: the dish channel matches the dish name, the ingredient channel does not.
    output = _output([_dish("eggplant", ["olive oil"])])
    variables = _vars(expected_dishes="eggplant", expected_ingredients="eggplant")

    dish_result = get_assert_dishes(output, variables)
    ingredient_result = get_assert_ingredients(output, variables)

    assert dish_result["pass"] is True
    assert ingredient_result["pass"] is False
