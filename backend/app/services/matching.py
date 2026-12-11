import json
import logging

from pydantic import BaseModel

from app.schemas import FoodState, MatchStatus
from app.services.usda import (
    CANDIDATE_LIMIT,
    MIN_MATCH_SCORE,
    FoodMatch,
    USDAClient,
    build_query_attempts,
    coerce_state,
    explain_candidate,
    normalize_food_name,
)

logger = logging.getLogger(__name__)

TOP_CANDIDATES_LOGGED = 5


class MatchDecision(BaseModel):
    """The deterministic outcome of matching one ingredient against USDA data."""

    status: MatchStatus
    query: str | None = None
    match: FoodMatch | None = None


class FoodMatcher:
    """Matches ingredient names to USDA foods deterministically.

    For each ingredient, rule-based alternative queries are generated
    (``build_query_attempts``), every alternative is searched, and the results are merged and
    deduplicated by FDC ID. The merged pool is scored with the shared ``score_candidate`` logic
    (name relevance, food type, state, form, specificity, unrelated-food penalty). The first
    search result is never taken silently: a minimum score is required, and the best candidate
    must carry a complete set of usable nutrition values. Repeated lookups are memoized.

    Every query attempt and the final decision emit structured DEBUG records (``usda_query`` and
    ``usda_match``) with the candidate counts, top candidates with score breakdowns, and the
    acceptance reason.
    """

    def __init__(
        self,
        client: USDAClient,
        *,
        min_score: float = MIN_MATCH_SCORE,
        candidate_limit: int = CANDIDATE_LIMIT,
    ) -> None:
        self._client = client
        self._min_score = min_score
        self._candidate_limit = candidate_limit
        self._memo: dict[tuple[str, str], MatchDecision] = {}

    def match(self, name: str, state: str | None = None) -> MatchDecision:
        canonical = normalize_food_name(name)
        food_state = coerce_state(state)
        key = (canonical, food_state.value)
        cached = self._memo.get(key)
        if cached is not None:
            return cached
        candidates, origins, primary = self._retrieve(name, canonical, food_state)
        decision = self._decide(name, canonical, food_state, candidates, origins, primary)
        self._memo[key] = decision
        return decision

    def retrieve(self, name: str, state: str | None = None) -> list[FoodMatch]:
        """Return the merged, FDC-ID-deduplicated candidate pool for an ingredient.

        Runs every rule-based query alternative (``build_query_attempts``) and deduplicates the
        results by FDC ID, without making any selection decision. Retained as the inspection seam
        for the query/dedup behavior (exercised by the matcher tests) since ``match`` no longer
        exposes the pool.
        """
        canonical = normalize_food_name(name)
        food_state = coerce_state(state)
        candidates, _, _ = self._retrieve(name, canonical, food_state)
        return candidates

    def _retrieve(
        self, original: str, canonical: str, state: FoodState
    ) -> tuple[list[FoodMatch], dict[int, str], str]:
        attempts = build_query_attempts(canonical, state)
        candidates_by_id: dict[int, FoodMatch] = {}
        origins: dict[int, str] = {}
        for attempt in attempts:
            found = self._client.search(attempt, state=state, limit=self._candidate_limit)
            self._log_query(original, state, attempt, len(found))
            for match in found:
                if match.fdc_id not in candidates_by_id:
                    candidates_by_id[match.fdc_id] = match
                    origins[match.fdc_id] = attempt
        return list(candidates_by_id.values()), origins, attempts[0]

    def _decide(
        self,
        original: str,
        canonical: str,
        state: FoodState,
        candidates: list[FoodMatch],
        origins: dict[int, str],
        query: str,
    ) -> MatchDecision:
        if not candidates:
            self._log(
                original,
                state,
                query,
                candidate_count=0,
                top_candidates=[],
                status=MatchStatus.UNMATCHED,
                reason="no_candidates",
            )
            return MatchDecision(status=MatchStatus.UNMATCHED, query=query)

        breakdowns = [explain_candidate(canonical, state, match) for match in candidates]
        order = sorted(range(len(candidates)), key=lambda i: breakdowns[i].total, reverse=True)
        ordered = [candidates[i] for i in order]
        ordered_breakdowns = [breakdowns[i] for i in order]
        scores = [breakdown.total for breakdown in ordered_breakdowns]

        top_candidates: list[dict[str, object]] = []
        for match, breakdown in zip(ordered, ordered_breakdowns, strict=True):
            if len(top_candidates) >= TOP_CANDIDATES_LOGGED:
                break
            top_candidates.append(
                {
                    "description": match.description,
                    "fdc_id": match.fdc_id,
                    "score": breakdown.total,
                    "breakdown": breakdown.model_dump(),
                }
            )

        common = {
            "candidate_count": len(candidates),
            "top_candidates": top_candidates,
            "best_score": scores[0],
            "min_score": self._min_score,
        }

        selected = ordered[0]
        if scores[0] < self._min_score:
            self._log(
                original,
                state,
                query,
                status=MatchStatus.UNMATCHED,
                reason="below_threshold",
                **common,
            )
            return MatchDecision(status=MatchStatus.UNMATCHED, query=query)

        if selected.nutrition_per_100g is None:
            # The identity matched, but USDA has no complete set of usable values. We never
            # invent gaps, so this is reported as unmatched and left to manual entry.
            self._log(
                original,
                state,
                query,
                status=MatchStatus.UNMATCHED,
                reason="no_nutrition",
                **common,
            )
            return MatchDecision(status=MatchStatus.UNMATCHED, query=query)

        matched_query = origins.get(selected.fdc_id, query)
        self._log(
            original,
            state,
            matched_query,
            status=MatchStatus.MATCHED,
            reason="matched",
            **common,
        )
        return MatchDecision(status=MatchStatus.MATCHED, query=matched_query, match=selected)

    @staticmethod
    def _log_query(original: str, state: FoodState, query: str, candidate_count: int) -> None:
        if not logger.isEnabledFor(logging.DEBUG):
            return
        record = {
            "event": "usda_query",
            "original_name": original,
            "state": state.value,
            "query": query,
            "candidate_count": candidate_count,
        }
        logger.debug("usda_query %s", json.dumps(record, default=str))

    @staticmethod
    def _log(original: str, state: FoodState, query: str, **fields: object) -> None:
        """Emit one structured DEBUG record for the final match decision."""
        if not logger.isEnabledFor(logging.DEBUG):
            return
        record = {
            "event": "usda_match",
            "original_name": original,
            "state": state.value,
            "query": query,
            **fields,
        }
        logger.debug("usda_match %s", json.dumps(record, default=str))
