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
from app.services.usda import FoodMatch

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

        dishes = [self._build_dish(dish) for dish in output.dishes]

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

    def _build_dish(self, dish: RecognizedDish) -> AnalyzedDish:
        pools: list[tuple[RecognizedIngredient, list[FoodMatch]]] = [
            (item, self._agent.retrieve(item.name, item.food_state)) for item in dish.ingredients
        ]
        selections = self._select_for_dish(dish.name, pools)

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
            selection = self._agent.select_candidates(dish_name, options)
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
        if selections is not None:
            # The LLM responded for this dish.
            match = _validated_candidate(selections.get(index), candidates)
            if match is not None:
                return MatchDecision(
                    status=MatchStatus.MATCHED, match=match, candidates=candidates
                )
            # No usable selection: classify without forcing a match.
            decision = self._agent.decide_from_candidates(
                ingredient.name, ingredient.food_state, candidates
            )
            status = (
                MatchStatus.AMBIGUOUS
                if decision.status is MatchStatus.AMBIGUOUS
                else MatchStatus.UNMATCHED
            )
            return MatchDecision(status=status, candidates=candidates)

        # Selection stage unavailable or failed: safe deterministic fallback.
        return self._agent.decide_from_candidates(
            ingredient.name, ingredient.food_state, candidates
        )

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
