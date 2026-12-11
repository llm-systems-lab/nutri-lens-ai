"""Custom Promptfoo assertions comparing a NutriLens analysis to Nutrition5k expectations.

Promptfoo runs these via the `python` assertion type with a file reference and a function name,
e.g. `value: file://assertions/nutrition5k.py:get_assert_calories`. Each function follows the
contract `fn(output, context) -> bool | float | {"pass": bool, "score": float, "reason": str}`.

Expected values are read from the test variables (`context["vars"]`), never hardcoded:
    ingredients        "name:grams;name:grams;..."  (Nutrition5k ground truth)
    expected_calories, expected_mass_g, expected_protein_g, expected_carbs_g, expected_fat_g

Numeric tolerances are read from the assertion config (`context["config"]`):
    relative_tolerance, absolute_tolerance            (numeric metrics)
    min_precision, min_recall                          (ingredient identification)

Missing / unmatched ingredients are surfaced explicitly; ingredient nutrition that is absent is
never treated as zero — the assertions report coverage and rely on USDA-derived totals only.
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable

DEFAULT_MIN_PRECISION = 0.5
DEFAULT_MIN_RECALL = 0.5
DEFAULT_RELATIVE_TOLERANCE = 0.30
DEFAULT_ABSOLUTE_TOLERANCE = 25.0


def _fail(reason: str) -> dict[str, Any]:
    return {"pass": False, "score": 0.0, "reason": reason}


def _guarded(fn: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    """Turn unexpected parsing/input errors into a clear failing assertion result."""

    def wrapper(output: Any, context: Any) -> dict[str, Any]:
        try:
            return fn(output, context)
        except Exception as exc:  # noqa: BLE001 - report any failure clearly
            return _fail(f"{fn.__name__}: {type(exc).__name__}: {exc}")

    wrapper.__name__ = fn.__name__
    wrapper.__doc__ = fn.__doc__
    return wrapper


def _prepare(output: Any, context: Any) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    data = output if isinstance(output, dict) else json.loads(output)
    if not isinstance(data, dict):
        raise ValueError("response is not a JSON object")
    context = context or {}
    variables = context.get("vars") or {}
    config = context.get("config") or {}
    return data, variables, config


def _iter_ingredients(data: dict[str, Any]):
    for dish in data.get("dishes") or []:
        for ingredient in dish.get("ingredients") or []:
            yield ingredient


def _normalize_name(name: str) -> str:
    text = str(name).lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _names_match(expected: str, actual: str) -> bool:
    e, a = _normalize_name(expected), _normalize_name(actual)
    if not e or not a:
        return False
    if e == a or e in a or a in e:
        return True
    e_tokens, a_tokens = set(e.split()), set(a.split())
    overlap = e_tokens & a_tokens
    if not overlap:
        return False
    return len(overlap) / min(len(e_tokens), len(a_tokens)) >= 0.5


def _expected_ingredients(variables: dict[str, Any]) -> list[tuple[str, float | None]]:
    raw = variables.get("ingredients") or ""
    parsed: list[tuple[str, float | None]] = []
    for part in str(raw).split(";"):
        part = part.strip()
        if not part:
            continue
        name, _, grams = part.partition(":")
        try:
            grams_value: float | None = float(grams) if grams else None
        except ValueError:
            grams_value = None
        parsed.append((name.strip(), grams_value))
    return parsed


def _within_tolerance(actual: float, expected: float, relative: float, absolute: float) -> bool:
    deviation = abs(actual - expected)
    if expected == 0:
        return deviation <= absolute
    return deviation <= absolute or deviation / abs(expected) <= relative


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _nutrition(data: dict[str, Any]) -> dict[str, float]:
    nutrition = data.get("nutrition") or {}
    return {
        "calories": float(nutrition.get("calories", 0.0)),
        "protein_g": float(nutrition.get("protein_g", 0.0)),
        "carbs_g": float(nutrition.get("carbs_g", 0.0)),
        "fat_g": float(nutrition.get("fat_g", 0.0)),
    }


def _coverage_note(data: dict[str, Any]) -> str:
    """Describe missing/unmatched ingredients so absent nutrition is never mistaken for zero."""
    unmatched = [
        str(ing.get("name"))
        for ing in _iter_ingredients(data)
        if ing.get("match_status") != "matched"
    ]
    without_nutrition = [
        str(ing.get("name")) for ing in _iter_ingredients(data) if ing.get("nutrition") is None
    ]
    missing = [str(name) for name in (data.get("missing_ingredients") or [])]
    parts = []
    if data.get("is_partial"):
        parts.append("is_partial=true")
    if missing:
        parts.append("missing_ingredients=" + ", ".join(missing))
    if without_nutrition:
        parts.append("no_usda_nutrition=" + ", ".join(without_nutrition))
    if unmatched:
        parts.append("unmatched=" + ", ".join(unmatched))
    note = "; ".join(parts) if parts else "all ingredients matched with nutrition"
    return f"[coverage: {note}; missing nutrition is excluded, not counted as zero]"


@_guarded
def get_assert_ingredients(output: Any, context: Any) -> dict[str, Any]:
    """Ingredient identification: normalized-name precision/recall against Nutrition5k truth."""
    data, variables, config = _prepare(output, context)
    min_precision = float(config.get("min_precision", DEFAULT_MIN_PRECISION))
    min_recall = float(config.get("min_recall", DEFAULT_MIN_RECALL))

    expected = _expected_ingredients(variables)
    actual = [str(ing.get("name", "")) for ing in _iter_ingredients(data)]
    actual = [name for name in actual if name.strip()]

    if not expected:
        return _fail("no expected ingredients in test vars (context.vars.ingredients)")

    matched_expected: set[int] = set()
    matched_actual: set[int] = set()
    for e_index, (expected_name, _) in enumerate(expected):
        for a_index, actual_name in enumerate(actual):
            if a_index in matched_actual:
                continue
            if _names_match(expected_name, actual_name):
                matched_expected.add(e_index)
                matched_actual.add(a_index)
                break

    recall = len(matched_expected) / len(expected)
    precision = len(matched_actual) / len(actual) if actual else 0.0
    score = 0.0 if recall + precision == 0 else (2 * precision * recall) / (precision + recall)
    passed = recall >= min_recall and precision >= min_precision

    missing = [expected[i][0] for i in range(len(expected)) if i not in matched_expected]
    extra = [actual[i] for i in range(len(actual)) if i not in matched_actual]
    reason = (
        f"identification recall={recall:.2f} (>= {min_recall}), precision={precision:.2f} "
        f"(>= {min_precision}); expected={[e[0] for e in expected]}; actual={actual}; "
        f"missing={missing}; extra={extra}"
    )
    return {"pass": passed, "score": round(score, 4), "reason": reason}


@_guarded
def get_assert_total_mass(output: Any, context: Any) -> dict[str, Any]:
    """Total ingredient mass (sum of estimated weights) vs expected mass in grams."""
    data, variables, config = _prepare(output, context)
    relative = float(config.get("relative_tolerance", DEFAULT_RELATIVE_TOLERANCE))
    absolute = float(config.get("absolute_tolerance", 50.0))

    actual_mass = sum(float(ing.get("estimated_weight_g", 0.0)) for ing in _iter_ingredients(data))
    expected_mass = float(variables["expected_mass_g"])
    deviation = actual_mass - expected_mass
    relative_deviation = deviation / expected_mass if expected_mass else float("inf")
    passed = _within_tolerance(actual_mass, expected_mass, relative, absolute)

    score = 0.0 if expected_mass == 0 else max(0.0, min(1.0, 1 - abs(relative_deviation)))
    reason = (
        f"total mass actual={_fmt(actual_mass)}g expected={_fmt(expected_mass)}g "
        f"deviation={_fmt(deviation)}g relative={relative_deviation:.2%} "
        f"(tolerance rel<= {relative:.0%} or abs<= {_fmt(absolute)}g) "
        f"{_coverage_note(data)}"
    )
    return {"pass": passed, "score": round(score, 4), "reason": reason}


@_guarded
def get_assert_calories(output: Any, context: Any) -> dict[str, Any]:
    """Total calories vs expected, using USDA-derived totals (missing nutrition excluded)."""
    data, variables, config = _prepare(output, context)
    relative = float(config.get("relative_tolerance", 0.35))
    absolute = float(config.get("absolute_tolerance", DEFAULT_ABSOLUTE_TOLERANCE))

    actual = _nutrition(data)["calories"]
    expected = float(variables["expected_calories"])
    deviation = actual - expected
    relative_deviation = deviation / expected if expected else float("inf")
    passed = _within_tolerance(actual, expected, relative, absolute)

    score = 0.0 if expected == 0 else max(0.0, min(1.0, 1 - abs(relative_deviation)))
    reason = (
        f"calories actual={_fmt(actual)}kcal expected={_fmt(expected)}kcal "
        f"deviation={_fmt(deviation)}kcal relative={relative_deviation:.2%} "
        f"(tolerance rel<= {relative:.0%} or abs<= {_fmt(absolute)}kcal) "
        f"{_coverage_note(data)}"
    )
    return {"pass": passed, "score": round(score, 4), "reason": reason}


@_guarded
def get_assert_macros(output: Any, context: Any) -> dict[str, Any]:
    """Protein/carbs/fat vs expected; each macro compared with its own tolerance."""
    data, variables, config = _prepare(output, context)
    relative = float(config.get("relative_tolerance", 0.35))
    absolute = float(config.get("absolute_tolerance", 5.0))

    actual = _nutrition(data)
    expected = {
        "protein_g": float(variables["expected_protein_g"]),
        "carbs_g": float(variables["expected_carbs_g"]),
        "fat_g": float(variables["expected_fat_g"]),
    }

    details = []
    within = 0
    for key, expected_value in expected.items():
        actual_value = actual[key]
        deviation = actual_value - expected_value
        relative_deviation = deviation / expected_value if expected_value else float("inf")
        ok = _within_tolerance(actual_value, expected_value, relative, absolute)
        within += 1 if ok else 0
        details.append(
            f"{key} actual={_fmt(actual_value)} expected={_fmt(expected_value)} "
            f"deviation={_fmt(deviation)} relative={relative_deviation:.2%} "
            f"[{'within' if ok else 'OUT'}]"
        )

    passed = within == len(expected)
    score = within / len(expected)
    reason = (
        f"macros within tolerance: {within}/{len(expected)} "
        f"(tolerance rel<= {relative:.0%} or abs<= {_fmt(absolute)}g); "
        + "; ".join(details)
        + f" {_coverage_note(data)}"
    )
    return {"pass": passed, "score": round(score, 4), "reason": reason}
