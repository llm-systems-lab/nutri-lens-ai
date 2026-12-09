import logging

import httpx
import pytest

from app.schemas import FoodState, NutritionValues
from app.services.errors import USDAApiError
from app.services.usda import (
    FoodMatch,
    USDAClient,
    build_query_attempts,
    normalize_food_name,
    rank_candidates,
    score_candidate,
)


def _client(payload: object, status_code: int = 200) -> USDAClient:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    transport = httpx.MockTransport(handler)
    return USDAClient(api_key="test-key", client=httpx.Client(transport=transport))


def _food(fdc_id: int, description: str, *, energy: float | None = 165.0) -> dict:
    nutrients = [
        {"nutrientId": 1003, "value": 31.02},
        {"nutrientId": 1004, "value": 3.57},
        {"nutrientId": 1005, "value": 0.0},
    ]
    if energy is not None:
        nutrients.append({"nutrientId": 1008, "value": energy})
    return {
        "fdcId": fdc_id,
        "description": description,
        "dataType": "SR Legacy",
        "foodNutrients": nutrients,
    }


SEARCH_PAYLOAD = {
    "foods": [
        _food(171477, "Chicken, broilers or fryers, breast, meat only, cooked, roasted"),
    ]
}

TWO_STATES_PAYLOAD = {
    "foods": [
        _food(1, "Chicken, broilers or fryers, breast, meat only, raw"),
        _food(2, "Chicken, broilers or fryers, breast, meat only, cooked, roasted"),
    ]
}


def test_search_parses_food_and_nutrition_per_100g() -> None:
    matches = _client(SEARCH_PAYLOAD).search("chicken breast")
    assert len(matches) == 1
    match = matches[0]
    assert match.fdc_id == 171477
    assert match.data_type == "SR Legacy"
    assert match.nutrition_per_100g is not None
    assert match.nutrition_per_100g.calories == 165.0
    assert match.nutrition_per_100g.protein_g == 31.02
    assert match.nutrition_per_100g.fat_g == 3.57
    assert match.nutrition_per_100g.carbs_g == 0.0


def test_search_uses_alternate_energy_nutrient() -> None:
    payload = {
        "foods": [
            {
                "fdcId": 2,
                "description": "Fallback energy food",
                "foodNutrients": [
                    {"nutrientId": 1003, "value": 1.0},
                    {"nutrientId": 1004, "value": 2.0},
                    {"nutrientId": 1005, "value": 3.0},
                    {"nutrientId": 2047, "value": 200.0},
                ],
            }
        ]
    }
    matches = _client(payload).search("x")
    assert matches[0].nutrition_per_100g.calories == 200.0


def test_search_leaves_incomplete_nutrition_as_none() -> None:
    payload = {"foods": [_food(3, "Mystery food", energy=None)]}
    matches = _client(payload).search("x")
    assert matches[0].nutrition_per_100g is None


def test_search_skips_entries_without_fdc_id() -> None:
    payload = {"foods": [{"description": "no id", "foodNutrients": []}]}
    assert _client(payload).search("x") == []


def test_search_prefers_requested_preparation_state() -> None:
    cooked_first = _client(TWO_STATES_PAYLOAD).search("chicken", state=FoodState.COOKED)
    assert cooked_first[0].fdc_id == 2

    raw_first = _client(TWO_STATES_PAYLOAD).search("chicken", state="raw")
    assert raw_first[0].fdc_id == 1


def test_search_keeps_order_for_unknown_state() -> None:
    matches = _client(TWO_STATES_PAYLOAD).search("chicken", state=FoodState.UNKNOWN)
    assert [match.fdc_id for match in matches] == [1, 2]


def test_search_raises_on_http_error() -> None:
    with pytest.raises(USDAApiError):
        _client({}, status_code=500).search("x")


def test_search_raises_on_unexpected_shape() -> None:
    with pytest.raises(USDAApiError):
        _client(["not", "an", "object"]).search("x")


def test_search_raises_without_api_key() -> None:
    with pytest.raises(USDAApiError):
        USDAClient(api_key="").search("x")


def _nutrients_food(fdc_id: int, description: str, nutrients: list[dict]) -> dict:
    return {
        "fdcId": fdc_id,
        "description": description,
        "dataType": "SR Legacy",
        "foodNutrients": nutrients,
    }


def test_search_treats_negative_nutrient_as_unavailable() -> None:
    payload = {
        "foods": [
            _nutrients_food(
                5,
                "Cranberries, dried, sweetened",
                [
                    {"nutrientId": 1003, "nutrientName": "Protein", "value": 0.1},
                    {"nutrientId": 1004, "nutrientName": "Total lipid (fat)", "value": 0.2},
                    {
                        "nutrientId": 1005,
                        "nutrientName": "Carbohydrate, by difference",
                        "value": -0.428,
                    },
                    {"nutrientId": 1008, "nutrientName": "Energy", "value": 308.0},
                ],
            )
        ]
    }
    match = _client(payload).search("cranberries")[0]

    assert match.nutrition_per_100g is None
    assert len(match.invalid_nutrients) == 1
    invalid = match.invalid_nutrients[0]
    assert invalid.nutrient_id == 1005
    assert invalid.nutrient_name == "Carbohydrate, by difference"
    assert invalid.value == -0.428


def test_search_treats_non_finite_nutrient_as_unavailable() -> None:
    body = (
        b'{"foods":[{"fdcId":6,"description":"Weird food","dataType":"SR Legacy",'
        b'"foodNutrients":[{"nutrientId":1005,"nutrientName":"Carbohydrate","value":NaN}]}]}'
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    client = USDAClient(
        api_key="test-key", client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    match = client.search("weird")[0]

    assert match.nutrition_per_100g is None
    assert match.invalid_nutrients[0].nutrient_id == 1005


def test_search_negative_primary_energy_falls_back_to_alternate() -> None:
    payload = {
        "foods": [
            _nutrients_food(
                7,
                "Fallback energy food",
                [
                    {"nutrientId": 1003, "value": 1.0},
                    {"nutrientId": 1004, "value": 2.0},
                    {"nutrientId": 1005, "value": 3.0},
                    {"nutrientId": 1008, "nutrientName": "Energy", "value": -1.0},
                    {
                        "nutrientId": 2047,
                        "nutrientName": "Energy (Atwater General Factors)",
                        "value": 250.0,
                    },
                ],
            )
        ]
    }
    match = _client(payload).search("x")[0]

    assert match.nutrition_per_100g is not None
    assert match.nutrition_per_100g.calories == 250.0
    assert [item.nutrient_id for item in match.invalid_nutrients] == [1008]


def test_search_logs_invalid_nutrients(caplog: pytest.LogCaptureFixture) -> None:
    payload = {
        "foods": [
            _nutrients_food(
                8,
                "Cranberries",
                [
                    {"nutrientId": 1003, "value": 0.1},
                    {"nutrientId": 1004, "value": 0.2},
                    {
                        "nutrientId": 1005,
                        "nutrientName": "Carbohydrate, by difference",
                        "value": -0.428,
                    },
                    {"nutrientId": 1008, "value": 308.0},
                ],
            )
        ]
    }
    with caplog.at_level(logging.WARNING, logger="app.services.usda"):
        _client(payload).search("cranberries")

    assert "1005" in caplog.text
    assert "Carbohydrate, by difference" in caplog.text


def test_search_preserves_valid_nutrition_alongside_invalid_entries() -> None:
    payload = {"foods": [_food(171477, "Chicken, cooked", energy=165.0)]}
    match = _client(payload).search("chicken")[0]

    assert match.nutrition_per_100g is not None
    assert match.nutrition_per_100g.calories == 165.0
    assert match.invalid_nutrients == []


def _fm(fdc_id: int, description: str) -> FoodMatch:
    return FoodMatch(
        fdc_id=fdc_id,
        description=description,
        data_type="SR Legacy",
        nutrition_per_100g=NutritionValues(
            calories=1.0, protein_g=1.0, carbs_g=1.0, fat_g=1.0
        ),
    )


def test_normalize_food_name_expands_aliases_and_singularizes() -> None:
    assert normalize_food_name("Mayo!") == "mayonnaise"
    assert normalize_food_name("Red  Grapes") == "red grape"
    assert normalize_food_name("Cranberries") == "cranberry"


def test_build_query_attempts_includes_state_and_fallbacks() -> None:
    assert build_query_attempts("cranberry", FoodState.DRIED) == [
        "cranberry",
        "dried cranberry",
        "cranberry dried",
        "dried cranberries",
    ]
    assert build_query_attempts("grape", FoodState.UNKNOWN) == ["grape", "grapes raw"]


def test_build_query_attempts_generates_rule_based_alternatives() -> None:
    assert build_query_attempts("pasta", FoodState.COOKED) == [
        "pasta",
        "cooked pasta",
        "pasta cooked",
    ]
    assert build_query_attempts("beef", FoodState.COOKED) == [
        "beef",
        "cooked beef",
        "beef cooked",
    ]
    assert build_query_attempts("tomato sauce", FoodState.UNKNOWN) == [
        "tomato sauce",
        "sauce tomato",
    ]
    assert build_query_attempts("parmesan", FoodState.UNKNOWN) == [
        "parmesan",
        "parmesan cheese",
    ]


def test_score_candidate_rewards_relevance_and_penalizes_conflicting_state() -> None:
    cooked = _fm(1, "Chicken, breast, meat only, cooked, roasted")
    raw = _fm(2, "Chicken, breast, meat only, raw")

    assert score_candidate("chicken breast", FoodState.COOKED, cooked) > score_candidate(
        "chicken breast", FoodState.COOKED, raw
    )


def test_score_candidate_has_no_state_preference_when_unknown() -> None:
    cooked = _fm(1, "Chicken, breast, cooked")
    raw = _fm(2, "Chicken, breast, raw")

    assert score_candidate("chicken breast", FoodState.UNKNOWN, cooked) == score_candidate(
        "chicken breast", FoodState.UNKNOWN, raw
    )


def test_rank_candidates_orders_by_score_best_first() -> None:
    matches = [_fm(1, "Cabbage, raw"), _fm(2, "Lettuce, cos or romaine, raw")]
    ranked = rank_candidates("lettuce", FoodState.UNKNOWN, matches)

    assert [match.fdc_id for match in ranked] == [2, 1]
