import json
import logging

import pytest

from app.schemas import FoodState, MatchStatus, NutritionValues
from app.services.matching import FoodMatcher
from app.services.usda import (
    MIN_MATCH_SCORE,
    FoodMatch,
    explain_candidate,
    normalize_food_name,
    score_candidate,
)


def _food(fdc_id: int, description: str) -> FoodMatch:
    return FoodMatch(
        fdc_id=fdc_id,
        description=description,
        data_type="SR Legacy",
        nutrition_per_100g=NutritionValues(
            calories=100.0, protein_g=1.0, carbs_g=2.0, fat_g=3.0
        ),
    )


class FakeClient:
    def __init__(self, responses: dict[str, list[FoodMatch]]) -> None:
        self._responses = responses
        self.queries: list[tuple[str, str]] = []

    def search(self, query: str, *, state: str = "unknown", limit: int = 5) -> list[FoodMatch]:
        self.queries.append((query, str(state)))
        return self._responses.get(query, [])


def test_normalize_food_name_expands_aliases_and_singularizes() -> None:
    assert normalize_food_name("Mayo!") == "mayonnaise"
    assert normalize_food_name("Red  Grapes") == "red grape"
    assert normalize_food_name("Dried Cranberries") == "dried cranberry"


def test_match_mayonnaise_via_alias() -> None:
    client = FakeClient({"mayonnaise": [_food(600, "Salad dressing, mayonnaise, regular")]})
    decision = FoodMatcher(client).match("mayo", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 600
    assert decision.query == "mayonnaise"


def test_match_chicken_breast_prefers_requested_state() -> None:
    client = FakeClient(
        {
            "chicken breast": [
                _food(1, "Chicken, broilers or fryers, breast, meat only, raw"),
                _food(2, "Chicken, broilers or fryers, breast, meat only, cooked, roasted"),
            ]
        }
    )
    decision = FoodMatcher(client).match("chicken breast", FoodState.COOKED)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 2


def test_match_red_grapes_uses_singular_name() -> None:
    client = FakeClient(
        {
            "red grape": [
                _food(100, "Grapes, red or green (European type, such as Thompson seedless), raw"),
                _food(101, "Grapes, muscadine"),
            ]
        }
    )
    decision = FoodMatcher(client).match("red grapes", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 100


def test_match_celery_ignores_less_relevant_candidates() -> None:
    client = FakeClient({"celery": [_food(200, "Celery, raw"), _food(201, "Celeriac, raw")]})
    decision = FoodMatcher(client).match("celery", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 200


def test_match_apples_uses_singular_name() -> None:
    client = FakeClient(
        {
            "apple": [
                _food(300, "Apple, raw, with skin"),
                _food(301, "Applesauce, canned, unsweetened"),
            ]
        }
    )
    decision = FoodMatcher(client).match("apples", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 300


def test_match_apple_raw_does_not_match_rose_apples() -> None:
    # "Rose-apples, raw" shares the token "apple" and matches the state, but it is a different
    # food, so it must not be accepted on the shared token alone.
    client = FakeClient({"apple": [_food(350, "Rose-apples, raw")]})
    decision = FoodMatcher(client).match("apple", FoodState.RAW)

    assert decision.status is MatchStatus.UNMATCHED
    assert decision.match is None


def test_match_apple_raw_prefers_generic_raw_apple() -> None:
    client = FakeClient(
        {
            "apple": [
                _food(350, "Rose-apples, raw"),
                _food(300, "Apple, raw, with skin"),
            ]
        }
    )
    decision = FoodMatcher(client).match("apple", FoodState.RAW)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 300


def test_match_apple_raw_unmatched_for_other_compound_apple_names() -> None:
    client = FakeClient({"apple": [_food(360, "Custard-apple, raw")]})
    decision = FoodMatcher(client).match("apple", FoodState.RAW)

    assert decision.status is MatchStatus.UNMATCHED
    assert decision.match is None


def test_score_penalizes_extra_primary_name_word() -> None:
    breakdown = explain_candidate("apple", FoodState.RAW, _food(1, "Rose-apples, raw"))

    assert breakdown.extra_primary_terms == ["rose"]
    assert breakdown.primary_penalty > 0.0
    assert breakdown.total < MIN_MATCH_SCORE


def test_match_lettuce_ignores_unrelated_candidates() -> None:
    client = FakeClient(
        {"lettuce": [_food(500, "Lettuce, cos or romaine, raw"), _food(501, "Cabbage, raw")]}
    )
    decision = FoodMatcher(client).match("lettuce", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 500


def test_match_dried_cranberries_uses_fallback_query() -> None:
    client = FakeClient(
        {
            "cranberry": [],
            "dried cranberry": [],
            "dried cranberries": [_food(400, "Cranberries, dried, sweetened")],
        }
    )
    decision = FoodMatcher(client).match("cranberries", FoodState.DRIED)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 400
    assert decision.query == "dried cranberries"
    assert client.queries[0][0] == "cranberry"
    assert client.queries[-1][0] == "dried cranberries"


def test_match_picks_best_when_candidates_are_close() -> None:
    client = FakeClient(
        {
            "olive oil": [
                _food(10, "Oil, olive, salad or cooking"),
                _food(11, "Oil, olive, extra virgin"),
            ]
        }
    )
    decision = FoodMatcher(client).match("olive oil", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id in {10, 11}


def test_match_unmatched_when_no_candidate_is_similar_enough() -> None:
    client = FakeClient({"quinoa": [_food(20, "Beef, ground, 85% lean meat")]})
    decision = FoodMatcher(client).match("quinoa", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.UNMATCHED
    assert decision.match is None


def test_match_unmatched_when_there_are_no_candidates() -> None:
    decision = FoodMatcher(FakeClient({})).match("quinoa", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.UNMATCHED


def test_match_unmatched_when_best_candidate_has_no_nutrition() -> None:
    # The identity is a good match, but USDA has no complete nutrition, so it is left to manual
    # entry rather than reported as a match with invented or zero values.
    incomplete = FoodMatch(fdc_id=42, description="Mystery, cooked", data_type="Foundation")
    client = FakeClient({"mystery": [incomplete]})

    decision = FoodMatcher(client).match("mystery", FoodState.COOKED)

    assert decision.status is MatchStatus.UNMATCHED
    assert decision.match is None


def test_match_memoizes_repeated_lookups() -> None:
    client = FakeClient({"mayonnaise": [_food(1, "Mayonnaise, regular")]})
    matcher = FoodMatcher(client)

    first = matcher.match("mayo", FoodState.UNKNOWN)
    queries_after_first = len(client.queries)
    second = matcher.match("mayo", FoodState.UNKNOWN)

    assert first is second
    assert len(client.queries) == queries_after_first


def test_retrieve_returns_deduped_pool_without_deciding() -> None:
    client = FakeClient(
        {
            "pasta": [_food(1, "Pasta, dry, enriched")],
            "cooked pasta": [_food(2, "Pasta, cooked, enriched")],
            "pasta cooked": [_food(2, "Pasta, cooked, enriched")],
        }
    )

    pool = FoodMatcher(client).retrieve("pasta", FoodState.COOKED)

    assert sorted(match.fdc_id for match in pool) == [1, 2]


def test_match_pasta_ignores_composite_candidate() -> None:
    client = FakeClient(
        {
            "pasta": [
                _food(700, "Pasta, cooked, enriched"),
                _food(701, "Beans, baked, canned, with pork and tomato sauce"),
            ]
        }
    )
    decision = FoodMatcher(client).match("pasta", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 700


def test_match_parmesan_prefers_the_named_cheese() -> None:
    client = FakeClient(
        {
            "parmesan": [
                _food(800, "Cheese, parmesan, hard"),
                _food(801, "Cheese, cheddar, sharp"),
            ]
        }
    )
    decision = FoodMatcher(client).match("parmesan", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 800


def test_match_tomato_sauce_rejects_composite_bean_dish() -> None:
    # The misleading composite is returned first; it must not be selected.
    client = FakeClient(
        {
            "tomato sauce": [
                _food(900, "Beans, baked, canned, with pork and tomato sauce"),
                _food(901, "Sauce, tomato, canned"),
            ]
        }
    )
    decision = FoodMatcher(client).match("tomato sauce", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 901


def test_match_tomato_sauce_unmatched_without_relevant_candidate() -> None:
    client = FakeClient(
        {"tomato sauce": [_food(900, "Beans, baked, canned, with pork and tomato sauce")]}
    )
    matcher = FoodMatcher(client)
    decision = matcher.match("tomato sauce", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.UNMATCHED
    assert decision.match is None
    assert [match.fdc_id for match in matcher.retrieve("tomato sauce", FoodState.UNKNOWN)] == [900]


def test_match_beef_ragu_unmatched_without_ragu_candidate() -> None:
    client = FakeClient(
        {
            "beef ragu": [
                _food(1000, "Sauce, pasta, spaghetti/marinara, ready-to-serve"),
                _food(1001, "Beef, ground, 85% lean meat"),
            ]
        }
    )
    decision = FoodMatcher(client).match("beef ragu", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.UNMATCHED
    assert decision.match is None


def _log_records(caplog: pytest.LogCaptureFixture) -> list[dict]:
    records = []
    for record in caplog.records:
        message = record.getMessage()
        if message.startswith("usda_match "):
            records.append(json.loads(message[len("usda_match ") :]))
    return records


def test_score_candidate_equals_breakdown_total() -> None:
    match = _food(1, "Pasta, cooked, enriched")
    assert score_candidate("pasta", FoodState.UNKNOWN, match) == explain_candidate(
        "pasta", FoodState.UNKNOWN, match
    ).total


def test_matching_logs_below_threshold_rejection(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="app.services.matching")
    client = FakeClient(
        {"tomato sauce": [_food(900, "Beans, baked, canned, with pork and tomato sauce")]}
    )

    decision = FoodMatcher(client).match("tomato sauce", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.UNMATCHED
    record = _log_records(caplog)[-1]
    assert record["event"] == "usda_match"
    assert record["original_name"] == "tomato sauce"
    assert record["state"] == "unknown"
    assert record["query"] == "tomato sauce"
    assert record["candidate_count"] == 1
    assert record["status"] == "unmatched"
    assert record["reason"] == "below_threshold"
    top = record["top_candidates"][0]
    assert top["description"] == "Beans, baked, canned, with pork and tomato sauce"
    breakdown = top["breakdown"]
    assert breakdown["relevance"] == 1.0
    assert breakdown["head_match"] == 1.0
    assert breakdown["unrelated_food_terms"] == ["bean", "pork"]
    assert breakdown["unrelated_food_penalty"] > 0.0


def test_matching_logs_matched_decision(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="app.services.matching")
    client = FakeClient({"pasta": [_food(700, "Pasta, cooked, enriched")]})

    FoodMatcher(client).match("pasta", FoodState.UNKNOWN)

    record = _log_records(caplog)[-1]
    assert record["status"] == "matched"
    assert record["reason"] == "matched"
    assert record["best_score"] >= record["min_score"]


def test_matching_logs_no_candidates(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG, logger="app.services.matching")

    FoodMatcher(FakeClient({})).match("quinoa", FoodState.UNKNOWN)

    record = _log_records(caplog)[-1]
    assert record["reason"] == "no_candidates"
    assert record["candidate_count"] == 0


def test_score_does_not_penalize_category_prefix_for_salmon() -> None:
    breakdown = explain_candidate(
        "salmon", FoodState.UNKNOWN, _food(1, "Fish, salmon, Atlantic, farmed, cooked, dry heat")
    )

    assert "fish" not in breakdown.unrelated_food_terms
    assert breakdown.unrelated_food_terms == []
    assert breakdown.form == 0.0
    assert breakdown.total >= MIN_MATCH_SCORE


def test_match_salmon_matches_fish_category_candidate() -> None:
    client = FakeClient(
        {"salmon": [_food(1, "Fish, salmon, Atlantic, farmed, cooked, dry heat")]}
    )

    decision = FoodMatcher(client).match("salmon", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 1


def test_score_penalizes_same_category_but_unrelated_food() -> None:
    breakdown = explain_candidate("lettuce", FoodState.UNKNOWN, _food(1, "Cabbage, raw"))

    assert "cabbage" in breakdown.unrelated_food_terms
    assert breakdown.unrelated_food_penalty > 0.0


def test_match_grated_parmesan_uses_form_signal() -> None:
    client = FakeClient(
        {
            "grated parmesan": [
                _food(2, "Cheese, parmesan, grated"),
                _food(3, "Cheese, parmesan, hard"),
            ]
        }
    )

    decision = FoodMatcher(client).match("grated parmesan", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 2


def test_match_plain_parmesan_picks_a_form() -> None:
    client = FakeClient(
        {
            "parmesan": [
                _food(2, "Cheese, parmesan, grated"),
                _food(3, "Cheese, parmesan, hard"),
            ]
        }
    )

    decision = FoodMatcher(client).match("parmesan", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id in {2, 3}


def test_match_cooked_pasta_prefers_cooked_over_dry() -> None:
    client = FakeClient(
        {
            "pasta": [
                _food(1, "Pasta, dry, enriched"),
                _food(2, "Pasta, cooked, enriched"),
            ]
        }
    )

    decision = FoodMatcher(client).match("pasta", FoodState.COOKED)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 2


def test_match_cooked_pasta_uses_state_alternatives_and_dedupes() -> None:
    client = FakeClient(
        {
            "pasta": [_food(1, "Pasta, dry, enriched")],
            "cooked pasta": [_food(2, "Pasta, cooked, enriched")],
            "pasta cooked": [_food(2, "Pasta, cooked, enriched")],
        }
    )

    matcher = FoodMatcher(client)
    decision = matcher.match("pasta", FoodState.COOKED)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 2
    # FDC 2 came back from two alternatives but appears once in the merged pool.
    assert sorted(match.fdc_id for match in matcher.retrieve("pasta", FoodState.COOKED)) == [1, 2]


def test_match_cooked_beef_uses_state_alternatives() -> None:
    client = FakeClient(
        {
            "beef": [_food(1, "Beef, ground, raw")],
            "cooked beef": [_food(2, "Beef, ground, cooked, pan-browned")],
        }
    )

    decision = FoodMatcher(client).match("beef", FoodState.COOKED)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 2


def test_match_tomato_sauce_uses_reversed_alternative() -> None:
    client = FakeClient(
        {
            "tomato sauce": [
                _food(1, "Beans, baked, canned, with pork and tomato sauce")
            ],
            "sauce tomato": [_food(2, "Sauce, tomato, canned")],
        }
    )

    decision = FoodMatcher(client).match("tomato sauce", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    assert decision.match is not None
    assert decision.match.fdc_id == 2


def test_match_parmesan_dedupes_shared_candidates() -> None:
    client = FakeClient(
        {
            "parmesan": [
                _food(2, "Cheese, parmesan, grated"),
                _food(3, "Cheese, parmesan, hard"),
            ],
            "parmesan cheese": [_food(2, "Cheese, parmesan, grated")],
        }
    )

    matcher = FoodMatcher(client)
    decision = matcher.match("parmesan", FoodState.UNKNOWN)

    assert decision.status is MatchStatus.MATCHED
    pool = matcher.retrieve("parmesan", FoodState.UNKNOWN)
    assert sorted(match.fdc_id for match in pool) == [2, 3]
