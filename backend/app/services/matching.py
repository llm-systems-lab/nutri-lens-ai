import json
import logging

from pydantic import BaseModel

from app.schemas import FoodState, MatchStatus
from app.services.usda import (
    AMBIGUOUS_MARGIN,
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
    candidates: list[FoodMatch] = []


class FoodMatcher:
    """Matches ingredient names to USDA foods deterministically.

    For each ingredient, rule-based alternative queries are generated
    (``build_query_attempts``), every alternative is searched, and the results are merged and
    deduplicated by FDC ID. The merged pool is then scored and decided with the shared
    ``score_candidate`` logic (name relevance, food type, state, form, specificity,
    unrelated-food penalty). The first search result is never taken silently: a minimum score is
    required, and near-tied candidates are reported as ambiguous. Repeated lookups for the same
    name/state are memoized.

    Every query attempt and the final decision emit structured DEBUG records (``usda_query`` and
    ``usda_match``) with the candidate counts, top candidates with score breakdowns, and the
    acceptance reason.
    """

    def __init__(
        self,
        client: USDAClient,
        *,
        min_score: float = MIN_MATCH_SCORE,
        ambiguous_margin: float = AMBIGUOUS_MARGIN,
        candidate_limit: int = CANDIDATE_LIMIT,
    ) -> None:
        self._client = client
        self._min_score = min_score
        self._ambiguous_margin = ambiguous_margin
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
        results by FDC ID, without making any selection decision.
        """
        canonical = normalize_food_name(name)
        food_state = coerce_state(state)
        candidates, _, _ = self._retrieve(name, canonical, food_state)
        return candidates

    def decide_from_candidates(
        self, name: str, state: str | None, candidates: list[FoodMatch]
    ) -> MatchDecision:
        """Apply the deterministic decision logic to an already-retrieved candidate pool."""
        canonical = normalize_food_name(name)
        food_state = coerce_state(state)
        return self._decide(name, canonical, food_state, list(candidates), {}, canonical)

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
            return MatchDecision(status=MatchStatus.UNMATCHED, query=query, candidates=[])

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

        if scores[0] < self._min_score:
            self._log(
                original,
                state,
                query,
                status=MatchStatus.UNMATCHED,
                reason="below_threshold",
                **common,
            )
            return MatchDecision(status=MatchStatus.UNMATCHED, query=query, candidates=ordered)

        runner_up = scores[1] if len(scores) > 1 else None
        margin = (scores[0] - runner_up) if runner_up is not None else None

        if (
            runner_up is not None
            and runner_up >= self._min_score
            and margin is not None
            and margin < self._ambiguous_margin
        ):
            self._log(
                original,
                state,
                query,
                status=MatchStatus.AMBIGUOUS,
                reason="insufficient_margin",
                runner_up_score=runner_up,
                margin=margin,
                ambiguous_margin=self._ambiguous_margin,
                **common,
            )
            return MatchDecision(status=MatchStatus.AMBIGUOUS, query=query, candidates=ordered)

        selected = ordered[0]
        matched_query = origins.get(selected.fdc_id, query)
        self._log(
            original,
            state,
            matched_query,
            status=MatchStatus.MATCHED,
            reason="matched",
            runner_up_score=runner_up,
            margin=margin,
            **common,
        )
        return MatchDecision(
            status=MatchStatus.MATCHED, query=matched_query, match=selected, candidates=ordered
        )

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
