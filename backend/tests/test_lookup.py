from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_matcher
from app.main import app
from app.schemas import FoodState, MatchStatus, NutritionValues
from app.services.errors import USDAApiError
from app.services.matching import MatchDecision
from app.services.usda import FoodMatch

client = TestClient(app)


def _match() -> FoodMatch:
    return FoodMatch(
        fdc_id=171477,
        description="Chicken, broilers or fryers, breast, meat only, cooked, roasted",
        data_type="SR Legacy",
        nutrition_per_100g=NutritionValues(
            calories=165.0, protein_g=31.0, carbs_g=0.0, fat_g=3.6
        ),
    )


class StubMatcher:
    def __init__(self, decision: MatchDecision | None = None, error: Exception | None = None):
        self._decision = decision
        self._error = error
        self.calls: list[tuple[str, str]] = []

    def match(self, name: str, state: Any = None) -> MatchDecision:
        self.calls.append((name, str(state)))
        if self._error is not None:
            raise self._error
        assert self._decision is not None
        return self._decision


@pytest.fixture
def _override_matcher():
    def _install(matcher: Any) -> None:
        app.dependency_overrides[get_matcher] = lambda: matcher

    yield _install
    app.dependency_overrides.pop(get_matcher, None)


def test_lookup_returns_matched_food_with_nutrition(_override_matcher: Any) -> None:
    matcher = StubMatcher(
        MatchDecision(status=MatchStatus.MATCHED, match=_match())
    )
    _override_matcher(matcher)

    response = client.post(
        "/api/v1/usda/lookup",
        json={"name": "chicken breast", "food_state": "cooked"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "matched"
    assert body["match"]["fdc_id"] == 171477
    assert body["match"]["nutrition_per_100g"]["calories"] == 165.0
    assert matcher.calls == [("chicken breast", "cooked")]


def test_lookup_returns_unmatched_when_nothing_suitable(_override_matcher: Any) -> None:
    _override_matcher(StubMatcher(MatchDecision(status=MatchStatus.UNMATCHED)))

    response = client.post("/api/v1/usda/lookup", json={"name": "mystery"})

    assert response.status_code == 200
    assert response.json() == {"status": "unmatched", "match": None}


def test_lookup_defaults_food_state_to_unknown(_override_matcher: Any) -> None:
    matcher = StubMatcher(MatchDecision(status=MatchStatus.UNMATCHED))
    _override_matcher(matcher)

    client.post("/api/v1/usda/lookup", json={"name": "mystery"})

    assert matcher.calls == [("mystery", FoodState.UNKNOWN.value)]


def test_lookup_rejects_empty_name(_override_matcher: Any) -> None:
    _override_matcher(StubMatcher(MatchDecision(status=MatchStatus.UNMATCHED)))

    response = client.post("/api/v1/usda/lookup", json={"name": ""})

    assert response.status_code == 422


def test_lookup_requires_name(_override_matcher: Any) -> None:
    _override_matcher(StubMatcher(MatchDecision(status=MatchStatus.UNMATCHED)))

    response = client.post("/api/v1/usda/lookup", json={})

    assert response.status_code == 422


def test_lookup_returns_502_on_usda_failure(_override_matcher: Any) -> None:
    _override_matcher(StubMatcher(error=USDAApiError("boom")))

    response = client.post("/api/v1/usda/lookup", json={"name": "chicken"})

    assert response.status_code == 502
    assert response.json()["detail"] == "USDA lookup failed."


def test_lookup_error_does_not_leak_upstream_details(_override_matcher: Any) -> None:
    # USDA errors embed the request URL (which carries the USDA API key), so the client must only
    # receive a generic message.
    leaked = "Client error for url 'https://api.nal.usda.gov/fdc/v1/foods/search?api_key=SECRET'"
    _override_matcher(StubMatcher(error=USDAApiError(f"USDA request failed: {leaked}")))

    response = client.post("/api/v1/usda/lookup", json={"name": "chicken"})

    assert response.status_code == 502
    detail = response.json()["detail"]
    assert "SECRET" not in detail
    assert "api_key" not in detail
    assert "api.nal.usda.gov" not in detail
