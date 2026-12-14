import logging
import math
import re
import time
from typing import Any

import httpx
from opentelemetry.trace import Status, StatusCode
from pydantic import BaseModel

from app import metrics
from app.schemas import FoodState, NutritionValues
from app.services.errors import USDAApiError
from app.tracing import get_tracer

logger = logging.getLogger(__name__)

_tracer = get_tracer()

# USDA FoodData Central nutrient identifiers (values in search results are per 100 g).
NUTRIENT_ENERGY_KCAL = 1008
NUTRIENT_ENERGY_KCAL_ALT = 2047
NUTRIENT_PROTEIN = 1003
NUTRIENT_FAT = 1004
NUTRIENT_CARBS = 1005

DEFAULT_DATA_TYPES = ["Foundation", "SR Legacy"]

# Keywords used to detect a food's preparation state.
STATE_KEYWORDS: dict[FoodState, tuple[str, ...]] = {
    FoodState.RAW: ("raw", "uncooked"),
    FoodState.COOKED: (
        "cooked",
        "roasted",
        "grilled",
        "baked",
        "boiled",
        "fried",
        "steamed",
        "broiled",
        "braised",
        "sauteed",
    ),
    FoodState.DRIED: ("dried", "dehydrated"),
    FoodState.CANNED: ("canned",),
}

# --- Food-name normalization -------------------------------------------------

# Shorthand expanded to canonical names before matching.
NAME_ALIASES = {
    "mayo": "mayonnaise",
    "mayonnaises": "mayonnaise",
    "yoghurt": "yogurt",
    "yogurts": "yogurt",
}

# Words ignored when comparing names: connective words plus every preparation word, since
# preparation is scored separately by the state signal below.
_CONNECTIVES = frozenset(
    {"and", "or", "with", "such", "as", "type", "types", "the", "of", "a", "an", "in", "on", "only"}
)
_PREP_WORDS = frozenset(word for words in STATE_KEYWORDS.values() for word in words)
STOPWORDS = _CONNECTIVES | _PREP_WORDS

# Distinct food nouns used to detect unrelated ingredients in a candidate description. A
# candidate that names foods the query does not mention (e.g. "beans" or "pork" for a
# "tomato sauce" query) is penalized, so composite dishes never win on a shared modifier alone.
# Broad category words that commonly prefix another food ("cheese", "sauce", "oil", "dressing")
# are deliberately excluded so they do not penalize legitimate matches.
FOOD_TERMS = frozenset(
    {
        # proteins
        "beef", "chicken", "pork", "turkey", "lamb", "veal", "fish", "salmon", "tuna", "shrimp",
        "bacon", "ham", "sausage", "egg",
        # legumes, grains, nuts
        "bean", "lentil", "chickpea", "pea", "rice", "pasta", "oat", "barley", "quinoa", "corn",
        "wheat", "almond", "peanut", "walnut", "cashew",
        # vegetables
        "potato", "tomato", "onion", "garlic", "carrot", "spinach", "kale", "broccoli",
        "mushroom", "pepper", "cucumber", "lettuce", "celery", "cabbage",
        # fruits
        "apple", "banana", "orange", "grape", "cranberry", "strawberry", "blueberry",
        "raspberry", "lemon", "lime", "peach", "pear", "mango", "pineapple", "avocado",
        # other distinct foods
        "yogurt", "honey", "chocolate", "parmesan", "mozzarella", "cheddar",
    }
)

# Explicit parent-child food relationships (child -> broader category). A category word that
# is an ancestor of a query food (e.g. "fish" for a "salmon" query) is the food's own hypernym,
# not an unrelated ingredient, so it must not be penalized. Only direct lineage is exempt --
# two foods sharing a category ("lettuce" vs "cabbage") are still treated as unrelated.
FOOD_TERM_PARENTS: dict[str, str] = {
    # seafood
    "salmon": "fish", "tuna": "fish", "cod": "fish", "trout": "fish", "haddock": "fish",
    "mackerel": "fish", "sardine": "fish", "shrimp": "fish", "prawn": "fish", "crab": "fish",
    "lobster": "fish", "oyster": "fish", "clam": "fish", "mussel": "fish",
    # meat
    "beef": "meat", "pork": "meat", "lamb": "meat", "veal": "meat", "chicken": "meat",
    "turkey": "meat", "bacon": "meat", "ham": "meat", "sausage": "meat",
    # dairy
    "cheddar": "cheese", "mozzarella": "cheese", "parmesan": "cheese",
    # fruit
    "apple": "fruit", "banana": "fruit", "orange": "fruit", "grape": "fruit",
    "cranberry": "fruit", "strawberry": "fruit", "blueberry": "fruit", "raspberry": "fruit",
    "lemon": "fruit", "lime": "fruit", "peach": "fruit", "pear": "fruit", "mango": "fruit",
    "pineapple": "fruit", "avocado": "fruit",
    # vegetables
    "tomato": "vegetable", "onion": "vegetable", "garlic": "vegetable", "carrot": "vegetable",
    "spinach": "vegetable", "kale": "vegetable", "broccoli": "vegetable", "mushroom": "vegetable",
    "pepper": "vegetable", "cucumber": "vegetable", "lettuce": "vegetable", "celery": "vegetable",
    "cabbage": "vegetable", "potato": "vegetable", "pea": "vegetable", "corn": "vegetable",
    # legumes, grains, nuts
    "bean": "legume", "lentil": "legume", "chickpea": "legume",
    "rice": "grain", "pasta": "grain", "oat": "grain", "barley": "grain", "quinoa": "grain",
    "wheat": "grain",
    "almond": "nut", "peanut": "nut", "walnut": "nut", "cashew": "nut",
}

# Preparation/form descriptors. When the query names a form (e.g. "grated"), a candidate that
# uses the same form is preferred and one that uses a different form is penalized; when the
# query names no form, this signal stays neutral (there is not enough information).
FORM_TERMS = frozenset(
    {
        "grated", "shredded", "sliced", "diced", "chopped", "minced", "ground", "crushed",
        "flaked", "powdered", "granulated", "mashed", "pureed", "whole", "halved", "quartered",
        "peeled", "boneless", "skinless", "hard", "soft", "firm", "crumbled", "melted",
    }
)

# --- Candidate scoring and decision thresholds -------------------------------
#
# A candidate score combines deterministic signals, each explained by its weight:
#   relevance     (x1.0)  - fraction of the query's normalized food tokens present in the
#                           candidate
#   head match    (x0.5)  - whether the query's primary food word (its last food token) is
#                           present; this is the "food type" signal
#   specificity   (x0.5)  - share of the candidate description that is relevant, which
#                           penalizes descriptions padded with unrelated ingredients
#   state         (x0.4)  - +1 for the requested preparation state, -1 for a conflicting one,
#                           0 when the state is unknown (no preference)
#   form          (+/-0.4) - +1 when the query names a form/preparation (e.g. "grated") and the
#                           candidate uses the same form, -1 when it uses a different one, 0
#                           when the query names no form (not enough information)
#   unrelated food (-0.6 per term) - each distinct food noun in the candidate that is neither in
#                           nor related (ancestor/descendant) to the query subtracts
#                           FOOD_TERM_PENALTY, so a shared modifier cannot carry an unrelated
#                           composite dish, while a category prefix like "fish" for salmon is
#                           exempt
#   primary name (-1.0 per term) - each word in the candidate's primary name (before the first
#                           comma) that is neither in the query nor a related/descriptive word
#                           subtracts PRIMARY_EXTRA_PENALTY, so a query token embedded in a
#                           different compound food name (e.g. "apple" inside "Rose-apples") is
#                           rejected instead of accepted on the shared token alone
#
# With these weights, a candidate must match every query food token and its head word to reach
# MIN_MATCH_SCORE (1.0 + 0.5 = 1.5), so the first search result is never taken blindly. The
# unrelated-food and extra-primary-name penalties can push an otherwise matching candidate back
# below the threshold (e.g. "Rose-apples, raw" for the query "apple").
RELEVANCE_WEIGHT = 1.0
HEAD_WEIGHT = 0.5
SPECIFICITY_WEIGHT = 0.5
STATE_WEIGHT = 0.4
FORM_WEIGHT = 0.4
FOOD_TERM_PENALTY = 0.6
# Penalty per extra word in the candidate's primary food name (the part before the first comma)
# that is neither in the query nor a related/descriptive word. USDA lists the food itself first,
# so an extra unrelated word there means a different food: for the query "apple", "Rose-apples"
# must not win just because it contains the token "apple".
PRIMARY_EXTRA_PENALTY = 1.0
MATCH_STATE_VALUE = 1.0
CONFLICTING_STATE_VALUE = -1.0
MATCH_FORM_VALUE = 1.0
CONFLICTING_FORM_VALUE = -1.0

# Acceptance threshold (configurable via Settings): a candidate must reach MIN_MATCH_SCORE to
# be selected for an ingredient; when none qualifies, the ingredient is left unmatched.
MIN_MATCH_SCORE = 1.5
CANDIDATE_LIMIT = 5
MAX_QUERY_ATTEMPTS = 5

# Rule-based alternative queries for common USDA naming variations (keyed by normalized name).
# These are searched in addition to the name and its state-qualified forms; candidates from all
# alternatives are merged and deduplicated by FDC ID before scoring.
FALLBACK_QUERIES = {
    "cranberry": ("dried cranberries",),
    "grape": ("grapes raw",),
    "celery": ("celery raw",),
    "lettuce": ("lettuce raw",),
    "apple": ("apple raw",),
}

# Rule-based synonym/variant queries (keyed by normalized name). No LLM is involved.
QUERY_VARIANTS = {
    "parmesan": ("parmesan cheese",),
    "mayonnaise": ("mayonnaise dressing",),
    "yogurt": ("yogurt plain",),
}


def coerce_state(state: FoodState | str | None) -> FoodState:
    if isinstance(state, FoodState):
        return state
    if isinstance(state, str):
        try:
            return FoodState(state.strip().lower())
        except ValueError:
            return FoodState.UNKNOWN
    return FoodState.UNKNOWN


def _singularize(token: str) -> str:
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith(("ses", "xes", "zes", "ches", "shes")) and len(token) > 3:
        return token[:-2]
    if token.endswith("s") and not token.endswith("ss") and len(token) > 2:
        return token[:-1]
    return token


def _canonical_token(token: str) -> str:
    return _singularize(NAME_ALIASES.get(token, token))


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _content_tokens(text: str) -> list[str]:
    return [t for t in (_canonical_token(raw) for raw in _tokenize(text)) if t not in STOPWORDS]


def normalize_food_name(name: str) -> str:
    """Lowercase, strip punctuation, singularize, and expand aliases for matching.

    The original (un-normalized) name is preserved by callers; this is only the search/match
    form.
    """
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return " ".join(_canonical_token(token) for token in cleaned.split())


def _state_term(state: FoodState, description: str) -> float:
    if state is FoodState.UNKNOWN:
        return 0.0
    text = description.lower()
    if any(keyword in text for keyword in STATE_KEYWORDS.get(state, ())):
        return MATCH_STATE_VALUE
    for other_state, keywords in STATE_KEYWORDS.items():
        if other_state is state:
            continue
        if any(keyword in text for keyword in keywords):
            return CONFLICTING_STATE_VALUE
    return 0.0


_FOOD_TERM_CHILDREN: dict[str, set[str]] = {}
for _child_term, _parent_term in FOOD_TERM_PARENTS.items():
    _FOOD_TERM_CHILDREN.setdefault(_parent_term, set()).add(_child_term)


def _ancestors(term: str) -> set[str]:
    """Broader categories of ``term`` (e.g. salmon -> fish -> ...)."""
    result: set[str] = set()
    current = term
    while current in FOOD_TERM_PARENTS:
        current = FOOD_TERM_PARENTS[current]
        if current in result:
            break
        result.add(current)
    return result


def _descendants(term: str) -> set[str]:
    """More specific foods of ``term`` (e.g. fish -> salmon, tuna, ...)."""
    result: set[str] = set()
    stack = [term]
    while stack:
        for child in _FOOD_TERM_CHILDREN.get(stack.pop(), ()):
            if child not in result:
                result.add(child)
                stack.append(child)
    return result


def _related_food_terms(query_tokens: set[str]) -> set[str]:
    """Query tokens plus any category/child food that shares a direct lineage with them.

    Direct lineage only: two foods sharing a parent ("lettuce" and "cabbage") stay unrelated.
    """
    related = set(query_tokens)
    for token in query_tokens:
        related |= _ancestors(token)
        related |= _descendants(token)
    return related


def _form_term(query_set: set[str], candidate_set: set[str]) -> float:
    """Signed form/preparation compatibility; 0 when the query names no form."""
    query_forms = query_set & FORM_TERMS
    if not query_forms:
        return 0.0
    candidate_forms = candidate_set & FORM_TERMS
    if query_forms & candidate_forms:
        return MATCH_FORM_VALUE
    if candidate_forms:
        return CONFLICTING_FORM_VALUE
    return 0.0


def _primary_tokens(description: str) -> list[str]:
    """Content tokens of a food's primary name (the text before the first comma).

    USDA names the food itself first, then comma-separated qualifiers, e.g. ``Apple, raw`` versus
    ``Rose-apples, raw``. Comparing a query against the primary name keeps a token that only
    appears inside a different compound name (``apple`` in ``rose apple``) from counting as the
    same food.
    """
    primary = description.split(",", 1)[0]
    return _content_tokens(primary)


class InvalidNutrient(BaseModel):
    """A USDA nutrient entry that could not be used (negative or non-finite value)."""

    nutrient_id: int | None = None
    nutrient_name: str | None = None
    value: float | None = None


class FoodMatch(BaseModel):
    fdc_id: int
    description: str
    data_type: str | None = None
    # None when USDA does not provide a complete set of usable values -- we never invent gaps.
    nutrition_per_100g: NutritionValues | None = None
    # Original USDA entries that were rejected, kept for tracing.
    invalid_nutrients: list[InvalidNutrient] = []


class ScoreBreakdown(BaseModel):
    """Component-wise view of a candidate's score, for diagnostics only."""

    relevance: float = 0.0
    head_match: float = 0.0
    specificity: float = 0.0
    state: float = 0.0
    form: float = 0.0
    unrelated_food_penalty: float = 0.0
    unrelated_food_terms: list[str] = []
    primary_penalty: float = 0.0
    extra_primary_terms: list[str] = []
    total: float = 0.0


def explain_candidate(query: str, state: FoodState, match: FoodMatch) -> "ScoreBreakdown":
    """Return the full score breakdown for a candidate. Sums to the same value as
    ``score_candidate`` (used for ranking) but exposes every component for diagnostics."""
    query_tokens = _content_tokens(query)
    if not query_tokens:
        return ScoreBreakdown()

    query_set = set(query_tokens)
    candidate_set = set(_content_tokens(match.description))
    relevant = sum(1 for token in query_tokens if token in candidate_set)
    relevance = relevant / len(query_tokens)
    head_match = 1.0 if query_tokens[-1] in candidate_set else 0.0
    specificity = relevant / len(candidate_set) if candidate_set else 0.0
    state_term = _state_term(state, match.description)
    form_term = _form_term(query_set, candidate_set)
    related_terms = _related_food_terms(query_set)
    unrelated_food_terms = sorted(
        token for token in candidate_set if token in FOOD_TERMS and token not in related_terms
    )
    unrelated_food_penalty = FOOD_TERM_PENALTY * len(unrelated_food_terms)

    # A query token that appears in the candidate's primary name, alongside other words that are
    # not part of the query and not related/descriptive, signals a different compound food (e.g.
    # "apple" inside "rose apple"). Penalize those extra primary words so the shared token alone
    # cannot win.
    primary_set = set(_primary_tokens(match.description))
    extra_primary_terms: list[str] = []
    if primary_set & query_set:
        extra_primary_terms = sorted(
            token
            for token in primary_set
            if token not in query_set and token not in related_terms and token not in FORM_TERMS
        )
    primary_penalty = PRIMARY_EXTRA_PENALTY * len(extra_primary_terms)

    total = (
        RELEVANCE_WEIGHT * relevance
        + HEAD_WEIGHT * head_match
        + SPECIFICITY_WEIGHT * specificity
        + STATE_WEIGHT * state_term
        + FORM_WEIGHT * form_term
        - unrelated_food_penalty
        - primary_penalty
    )
    return ScoreBreakdown(
        relevance=relevance,
        head_match=head_match,
        specificity=specificity,
        state=state_term,
        form=FORM_WEIGHT * form_term,
        unrelated_food_penalty=unrelated_food_penalty,
        unrelated_food_terms=unrelated_food_terms,
        primary_penalty=primary_penalty,
        extra_primary_terms=extra_primary_terms,
        total=total,
    )


def score_candidate(query: str, state: FoodState, match: FoodMatch) -> float:
    """Deterministic relevance score used to rank and select USDA candidates."""
    return explain_candidate(query, state, match).total


def rank_candidates(query: str, state: FoodState, matches: list[FoodMatch]) -> list[FoodMatch]:
    """Order candidates best-first by score; ties keep their original (API) order."""
    return sorted(matches, key=lambda match: score_candidate(query, state, match), reverse=True)


def build_query_attempts(canonical: str, state: FoodState) -> list[str]:
    """Generate a small, ordered set of alternative USDA queries by rule.

    Order: the name, state-qualified forms ("cooked pasta", "pasta cooked"), synonym variants,
    the reversed word order for multi-word names ("tomato sauce" -> "sauce tomato"), and
    targeted fallbacks. Duplicates are removed and the list is capped at MAX_QUERY_ATTEMPTS.
    """
    attempts = [canonical]
    if state is not FoodState.UNKNOWN:
        attempts.append(f"{state.value} {canonical}")
        attempts.append(f"{canonical} {state.value}")
    attempts.extend(QUERY_VARIANTS.get(canonical, ()))

    tokens = canonical.split()
    if len(tokens) > 1:
        attempts.append(" ".join(reversed(tokens)))

    attempts.extend(FALLBACK_QUERIES.get(canonical, ()))

    seen: set[str] = set()
    ordered: list[str] = []
    for attempt in attempts:
        attempt = attempt.strip()
        if attempt and attempt not in seen:
            seen.add(attempt)
            ordered.append(attempt)
    return ordered[:MAX_QUERY_ATTEMPTS]


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class USDAClient:
    """Minimal client for the USDA FoodData Central search endpoint."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.nal.usda.gov/fdc/v1",
        client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout)

    def search(
        self, query: str, *, state: FoodState | str | None = None, limit: int = 5
    ) -> list[FoodMatch]:
        with _tracer.start_as_current_span(
            "usda.food_lookup", record_exception=False, set_status_on_exception=False
        ) as span:
            # Safe attribute only: never the query, full responses, or the API key.
            span.set_attribute("operation.name", "food_lookup")
            lookup_start = time.perf_counter()
            try:
                matches = self._search(query, state=state, limit=limit)
            except USDAApiError as exc:
                span.record_exception(exc)
                span.set_status(Status(StatusCode.ERROR))
                logger.error(
                    "usda lookup failed",
                    extra={"event": "usda.lookup.failure", "error.type": type(exc).__name__},
                )
                raise
            else:
                logger.info("usda lookup succeeded", extra={"event": "usda.lookup.success"})
                return matches
            finally:
                metrics.usda_lookup_duration.record(time.perf_counter() - lookup_start)

    def _search(
        self, query: str, *, state: FoodState | str | None = None, limit: int = 5
    ) -> list[FoodMatch]:
        if not self._api_key:
            raise USDAApiError("USDA API key is not configured.")

        food_state = coerce_state(state)
        # Fetch extra candidates so scoring/ranking has enough to choose from.
        page_size = limit * 3

        try:
            response = self._client.post(
                f"{self._base_url}/foods/search",
                params={"api_key": self._api_key},
                json={
                    "query": query,
                    "pageSize": page_size,
                    "dataType": DEFAULT_DATA_TYPES,
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise USDAApiError(f"USDA request failed: {exc}") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise USDAApiError("USDA returned an invalid response.") from exc

        foods = payload.get("foods") if isinstance(payload, dict) else None
        if not isinstance(foods, list):
            raise USDAApiError("USDA returned an unexpected response shape.")

        matches = [self._parse_food(food) for food in foods if food.get("fdcId")]
        matches = rank_candidates(query, food_state, matches)
        return matches[:limit]

    @staticmethod
    def _parse_food(food: dict[str, Any]) -> FoodMatch:
        by_id: dict[int, dict[str, Any]] = {}
        for nutrient in food.get("foodNutrients", []):
            nutrient_id = nutrient.get("nutrientId")
            if nutrient_id is not None and nutrient_id not in by_id:
                by_id[nutrient_id] = nutrient

        invalid: list[InvalidNutrient] = []

        def read(*nutrient_ids: int) -> float | None:
            for nutrient_id in nutrient_ids:
                entry = by_id.get(nutrient_id)
                if entry is None:
                    continue
                value = _to_float(entry.get("value"))
                if value is None:
                    continue
                # USDA sometimes reports negatives (e.g. "Carbohydrate, by difference") and
                # non-finite values. These are not usable, so we treat them as unavailable
                # rather than clamping them to zero.
                if not math.isfinite(value) or value < 0:
                    invalid.append(
                        InvalidNutrient(
                            nutrient_id=nutrient_id,
                            nutrient_name=entry.get("nutrientName"),
                            value=value,
                        )
                    )
                    continue
                return value
            return None

        calories = read(NUTRIENT_ENERGY_KCAL, NUTRIENT_ENERGY_KCAL_ALT)
        protein = read(NUTRIENT_PROTEIN)
        carbs = read(NUTRIENT_CARBS)
        fat = read(NUTRIENT_FAT)

        nutrition: NutritionValues | None = None
        if None not in (calories, protein, carbs, fat):
            nutrition = NutritionValues(
                calories=float(calories),
                protein_g=float(protein),
                carbs_g=float(carbs),
                fat_g=float(fat),
            )
        elif invalid:
            logger.warning(
                "USDA food %s has unusable nutrient values: %s",
                food.get("fdcId"),
                [(item.nutrient_id, item.nutrient_name, item.value) for item in invalid],
            )

        data_type = food.get("dataType")
        return FoodMatch(
            fdc_id=int(food["fdcId"]),
            description=str(food.get("description", "")),
            data_type=str(data_type) if data_type else None,
            nutrition_per_100g=nutrition,
            invalid_nutrients=invalid,
        )
