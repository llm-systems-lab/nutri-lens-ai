from app.schemas import (
    AgentOutput,
    AnalysisResult,
    AnalyzedDish,
    AnalyzedIngredient,
    MatchStatus,
    NutritionValues,
    RecognizedDish,
    RecognizedIngredient,
)
from app.services.agent import FoodVisionAgent
from app.services.errors import NotFoodImageError
from app.services.matching import MatchDecision
from app.services.selection import CandidateOption, IngredientCandidates
from app.services.usda import AMBIGUOUS_MARGIN, FoodMatch, _content_tokens, score_candidate

# Used when the model rejects an image but does not supply a reason.
DEFAULT_REJECTION_REASON = (
    "This doesn't look like a food photo. Please upload a photo of a meal, ingredients, or "
    "packaged food."
)


def _scale(nutrition: NutritionValues, grams: float) -> NutritionValues:
    """Scale per-100 g nutrition to an ingredient's weight. Deterministic, no LLM involved."""
    factor = grams / 100.0
    return NutritionValues(
        calories=round(nutrition.calories * factor, 2),
        protein_g=round(nutrition.protein_g * factor, 2),
        carbs_g=round(nutrition.carbs_g * factor, 2),
        fat_g=round(nutrition.fat_g * factor, 2),
    )


def _nutrition_source(match: FoodMatch) -> str | None:
    if match.nutrition_per_100g is None:
        return None
    if match.data_type:
        return f"USDA FoodData Central ({match.data_type})"
    return "USDA FoodData Central"


def _zero() -> NutritionValues:
    return NutritionValues(calories=0.0, protein_g=0.0, carbs_g=0.0, fat_g=0.0)


def _add(left: NutritionValues, right: NutritionValues) -> NutritionValues:
    return NutritionValues(
        calories=round(left.calories + right.calories, 2),
        protein_g=round(left.protein_g + right.protein_g, 2),
        carbs_g=round(left.carbs_g + right.carbs_g, 2),
        fat_g=round(left.fat_g + right.fat_g, 2),
    )


def _validated_candidate(
    selected_fdc_id: int | None, candidates: list[FoodMatch]
) -> FoodMatch | None:
    """Return the selected candidate only if its FDC ID is actually in the supplied pool."""
    if selected_fdc_id is None:
        return None
    for match in candidates:
        if match.fdc_id == selected_fdc_id:
            return match
    return None


def _shares_food_token(name: str, description: str) -> bool:
    """Whether a candidate description shares a food token with the ingredient name.

    Uses the same tokenization as scoring and tolerates simple prefix/suffix variation (e.g.
    ``potato`` vs ``potatoes``), so it flags clearly different foods (e.g. ``wheat`` for a
    ``potato`` query) without rejecting a correct candidate that differs only in plural form.
    """
    query_tokens = _content_tokens(name)
    candidate_tokens = _content_tokens(description)
    if not query_tokens or not candidate_tokens:
        return False
    for query_token in query_tokens:
        for candidate_token in candidate_tokens:
            if (
                query_token == candidate_token
                or query_token in candidate_token
                or candidate_token in query_token
            ):
                return True
    return False


def _candidate_option(match: FoodMatch) -> CandidateOption:
    return CandidateOption(
        fdc_id=match.fdc_id,
        description=match.description,
        data_type=match.data_type,
        nutrition_per_100g=match.nutrition_per_100g,
    )


class NutritionAnalyzer:
    """Turns a food photo into a nutrition breakdown using a vision agent plus USDA data.

    Pipeline per dish: the vision agent recognizes ingredients; for each ingredient the
    deterministic matcher retrieves and deduplicates USDA candidates; an LLM then selects one
    candidate per ingredient in a single structured call per dish. Selections are validated
    against the real candidate pool in Python, and all calorie/macro arithmetic stays here.

    When the LLM stage is unavailable or fails, the deterministic matcher decides instead.
    """

    def __init__(self, agent: FoodVisionAgent) -> None:
        self._agent = agent

    def analyze(self, *, image: bytes, content_type: str, filename: str) -> AnalysisResult:
        output: AgentOutput = self._agent.identify(image, content_type)

        # Stop immediately for non-food images: no USDA retrieval and no candidate selection.
        if not output.is_food_image:
            reason = (output.rejection_reason or "").strip() or DEFAULT_REJECTION_REASON
            raise NotFoodImageError(reason)

        dishes = [
            self._build_dish(dish, image=image, content_type=content_type)
            for dish in output.dishes
        ]

        total = _zero()
        is_partial = False
        missing: list[str] = []
        for dish in dishes:
            total = _add(total, dish.nutrition)
            is_partial = is_partial or dish.is_partial
            for name in dish.missing_ingredients:
                if name not in missing:
                    missing.append(name)

        return AnalysisResult(
            filename=filename,
            content_type=content_type,
            dishes=dishes,
            nutrition=total,
            is_partial=is_partial,
            missing_ingredients=missing,
        )

    def _build_dish(
        self, dish: RecognizedDish, *, image: bytes, content_type: str
    ) -> AnalyzedDish:
        pools: list[tuple[RecognizedIngredient, list[FoodMatch]]] = [
            (item, self._agent.retrieve(item.name, item.food_state)) for item in dish.ingredients
        ]
        selections = self._select_for_dish(
            dish.name, pools, image=image, content_type=content_type
        )

        ingredients = [
            self._build_ingredient(item, self._resolve(index, item, candidates, selections))
            for index, (item, candidates) in enumerate(pools)
        ]
        total = _zero()
        missing: list[str] = []
        for ingredient in ingredients:
            if ingredient.nutrition is not None:
                total = _add(total, ingredient.nutrition)
            else:
                # No nutrition data: keep it out of the totals and report it as missing.
                missing.append(ingredient.name)
        return AnalyzedDish(
            name=dish.name,
            ingredients=ingredients,
            nutrition=total,
            is_partial=bool(missing),
            missing_ingredients=missing,
        )

    def _select_for_dish(
        self,
        dish_name: str,
        pools: list[tuple[RecognizedIngredient, list[FoodMatch]]],
        *,
        image: bytes,
        content_type: str,
    ) -> dict[int, int | None] | None:
        """One LLM structured call per dish. Returns index->selected_fdc_id, or None on error."""
        options = [
            IngredientCandidates(
                index=index,
                name=item.name,
                food_state=item.food_state,
                estimated_weight_g=item.estimated_weight_g,
                candidates=[_candidate_option(match) for match in candidates],
            )
            for index, (item, candidates) in enumerate(pools)
        ]
        try:
            selection = self._agent.select_candidates(
                dish_name, options, image=image, content_type=content_type
            )
        except Exception:  # noqa: BLE001 - any LLM failure falls back to deterministic matching
            return None
        if selection is None:
            return None
        return {item.ingredient_index: item.selected_fdc_id for item in selection.selections}

    def _resolve(
        self,
        index: int,
        ingredient: RecognizedIngredient,
        candidates: list[FoodMatch],
        selections: dict[int, int | None] | None,
    ) -> MatchDecision:
        if selections is None:
            # Selection stage unavailable or failed: safe deterministic fallback.
            return self._agent.decide_from_candidates(
                ingredient.name, ingredient.food_state, candidates
            )

        # The LLM responded for this dish.
        selected = _validated_candidate(selections.get(index), candidates)
        if selected is not None and self._llm_selection_is_supported(
            ingredient, candidates, selected
        ):
            return MatchDecision(
                status=MatchStatus.MATCHED, match=selected, candidates=candidates
            )

        decision = self._agent.decide_from_candidates(
            ingredient.name, ingredient.food_state, candidates
        )

        if (
            selected is not None
            and decision.status is MatchStatus.AMBIGUOUS
            and decision.candidates
            and _shares_food_token(ingredient.name, selected.description)
        ):
            # The retrieved candidates are too close for the deterministic matcher to decide
            # (e.g. several cooked potatoes whose scores tie within the ambiguity margin). The
            # selector's pick is a related food, so let it resolve the tie by accepting the
            # deterministic best. The rejected pick itself is never forced, so a wrong-but-related
            # pick such as "Potato flour" beside a regular potato still yields the potato.
            return MatchDecision(
                status=MatchStatus.MATCHED,
                match=decision.candidates[0],
                candidates=candidates,
            )

        if selected is not None:
            # The LLM pick is neither the deterministic best nor within the ambiguity margin, so
            # defer to the deterministic decision instead of forcing the LLM's choice.
            return decision

        # No usable selection id: classify without forcing a match (unchanged behavior).
        status = (
            MatchStatus.AMBIGUOUS
            if decision.status is MatchStatus.AMBIGUOUS
            else MatchStatus.UNMATCHED
        )
        return MatchDecision(status=status, candidates=candidates)

    def _llm_selection_is_supported(
        self,
        ingredient: RecognizedIngredient,
        candidates: list[FoodMatch],
        selected: FoodMatch,
    ) -> bool:
        """Guard the LLM's semantic choice against clearly unrelated picks.

        The CandidateSelector is trusted to make the final choice; this only rejects a pick that
        (a) shares no food token with the ingredient (a clearly different food, e.g. ``wheat
        flour`` for a ``potato`` query) or (b) is materially worse than the best retrieved
        candidate (e.g. ``Potato flour`` when a plain potato is available). Weak absolute
        deterministic scores never reject on their own, so a lone relevant candidate can still
        be matched.
        """
        if not _shares_food_token(ingredient.name, selected.description):
            return False

        decision = self._agent.decide_from_candidates(
            ingredient.name, ingredient.food_state, candidates
        )
        if not decision.candidates:
            return False

        best = decision.candidates[0]
        if best.fdc_id == selected.fdc_id:
            return True

        best_score = score_candidate(ingredient.name, ingredient.food_state, best)
        selected_score = score_candidate(ingredient.name, ingredient.food_state, selected)
        return (best_score - selected_score) < AMBIGUOUS_MARGIN

    def _build_ingredient(
        self, ingredient: RecognizedIngredient, decision: MatchDecision
    ) -> AnalyzedIngredient:
        common = {
            "name": ingredient.name,
            "food_state": ingredient.food_state,
            "estimated_weight_g": ingredient.estimated_weight_g,
            "identification_confidence": ingredient.identification_confidence,
            "portion_confidence": ingredient.portion_confidence,
            "confidence": ingredient.identification_confidence,
        }

        if decision.status is not MatchStatus.MATCHED or decision.match is None:
            # Unmatched or ambiguous: no USDA entry is selected, so no nutrition is reported.
            return AnalyzedIngredient(**common, match_status=decision.status)

        match = decision.match
        if match.nutrition_per_100g is None:
            # Matched by identity, but USDA lacks complete values -- do not invent them.
            return AnalyzedIngredient(
                **common,
                match_status=MatchStatus.MATCHED,
                matched_fdc_id=match.fdc_id,
                matched_description=match.description,
            )

        return AnalyzedIngredient(
            **common,
            match_status=MatchStatus.MATCHED,
            matched_fdc_id=match.fdc_id,
            matched_description=match.description,
            nutrition_source=_nutrition_source(match),
            nutrition_per_100g=match.nutrition_per_100g,
            nutrition=_scale(match.nutrition_per_100g, ingredient.estimated_weight_g),
        )
