import httpx
import pytest

from app.services.errors import USDAApiError
from app.services.usda import USDAClient


def _client(payload: object, status_code: int = 200) -> USDAClient:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    transport = httpx.MockTransport(handler)
    return USDAClient(api_key="test-key", client=httpx.Client(transport=transport))


SEARCH_PAYLOAD = {
    "foods": [
        {
            "fdcId": 171477,
            "description": "Chicken, broilers or fryers, breast, meat only, cooked, roasted",
            "foodNutrients": [
                {"nutrientId": 1003, "value": 31.02},
                {"nutrientId": 1004, "value": 3.57},
                {"nutrientId": 1005, "value": 0.0},
                {"nutrientId": 1008, "value": 165.0},
            ],
        }
    ]
}


def test_search_parses_food_and_nutrition_per_100g() -> None:
    matches = _client(SEARCH_PAYLOAD).search("chicken breast")
    assert len(matches) == 1
    match = matches[0]
    assert match.fdc_id == 171477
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
                "foodNutrients": [{"nutrientId": 2047, "value": 200.0}],
            }
        ]
    }
    matches = _client(payload).search("x")
    assert matches[0].nutrition_per_100g.calories == 200.0


def test_search_skips_entries_without_fdc_id() -> None:
    payload = {"foods": [{"description": "no id", "foodNutrients": []}]}
    assert _client(payload).search("x") == []


def test_search_raises_on_http_error() -> None:
    with pytest.raises(USDAApiError):
        _client({}, status_code=500).search("x")


def test_search_raises_on_unexpected_shape() -> None:
    with pytest.raises(USDAApiError):
        _client(["not", "an", "object"]).search("x")


def test_search_raises_without_api_key() -> None:
    with pytest.raises(USDAApiError):
        USDAClient(api_key="").search("x")
