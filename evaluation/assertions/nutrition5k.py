"""Custom Promptfoo assertions for the NutriLens image evaluation.

Promptfoo runs these via the `python` assertion type with a file reference and a function name,
e.g. `value: file://assertions/nutrition5k.py:get_assert_ingredients`. Each function follows the
contract `fn(output, context) -> bool | float | {"pass": bool, "score": float, "reason": str}`.

Scope: these assertions evaluate the **image analysis** returned by `POST /api/v1/analyze` --
dish identification and ingredient identification/completeness against the Nutrition5k ground
truth. The endpoint returns the vision agent's complete initial analysis (dishes, ingredients,
estimated weights, and the agent's own nutrition estimates); structure and estimate validity are
checked by the JavaScript assertions in the YAML config.

Deliberately out of scope: exact weight, calorie, or macro accuracy. The agent's weights and
nutrition are estimates, so no mass/calorie/macro comparison is enforced here. Deterministic USDA
matching and nutrition-scaling tests live with the backend unit tests (``backend/tests``) and are
kept separate from this image evaluation.

Expected values are read from the test variables (``context["vars"]``), never hardcoded:
    expected_dishes       "name;name;..."  (foods expected to be identified as dishes)
    expected_ingredients  "name;name;..."  (ingredients expected to be identified)

Matching tolerances are read from the assertion config (``context["config"]``):
    min_precision, min_recall
"""

from __future__ import annotations

import json
import re
from typing import Any, Callable, Iterable

DEFAULT_MIN_PRECISION = 0.5
DEFAULT_MIN_RECALL = 0.5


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


def _iter_dishes(data: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for dish in data.get("dishes") or []:
        if isinstance(dish, dict):
            yield dish


def _iter_ingredients(data: dict[str, Any]) -> Iterable[dict[str, Any]]:
    for dish in _iter_dishes(data):
        for ingredient in dish.get("ingredients") or []:
            if isinstance(ingredient, dict):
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


def _expected_names(variables: dict[str, Any], key: str) -> list[str]:
    """Parse a semicolon-separated name list, tolerating a legacy ``name:grams`` entry."""
    raw = variables.get(key) or ""
    names: list[str] = []
    for part in str(raw).split(";"):
        part = part.strip()
        if not part:
            continue
        name = part.partition(":")[0].strip()
        if name:
            names.append(name)
    return names


def _coverage_note(data: dict[str, Any]) -> str:
    """Summarize what was recognized; identification only, no weight/nutrition accuracy."""
    dish_count = sum(1 for _ in _iter_dishes(data))
    ingredient_count = sum(1 for _ in _iter_ingredients(data))
    return (
        f"[coverage: {dish_count} dish(es), {ingredient_count} ingredient(s) recognized; "
        f"identification only -- no weight, calorie, or macro accuracy is asserted]"
    )


def _identify(
    data: dict[str, Any],
    expected: list[str],
    actual: list[str],
    config: dict[str, Any],
    label: str,
) -> dict[str, Any]:
    min_precision = float(config.get("min_precision", DEFAULT_MIN_PRECISION))
    min_recall = float(config.get("min_recall", DEFAULT_MIN_RECALL))

    if not expected:
        return _fail(f"no expected {label} in test vars")

    matched_expected: set[int] = set()
    matched_actual: set[int] = set()
    for e_index, expected_name in enumerate(expected):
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

    missing = [expected[i] for i in range(len(expected)) if i not in matched_expected]
    extra = [actual[i] for i in range(len(actual)) if i not in matched_actual]
    reason = (
        f"{label} recall={recall:.2f} (>= {min_recall}), precision={precision:.2f} "
        f"(>= {min_precision}); expected={expected}; actual={actual}; "
        f"missing={missing}; extra={extra} {_coverage_note(data)}"
    )
    return {"pass": passed, "score": round(score, 4), "reason": reason}


@_guarded
def get_assert_dishes(output: Any, context: Any) -> dict[str, Any]:
    """Dish identification: expected foods matched against the returned dish names."""
    data, variables, config = _prepare(output, context)
    expected = _expected_names(variables, "expected_dishes")
    actual = [str(dish.get("name", "")) for dish in _iter_dishes(data)]
    actual = [name for name in actual if name.strip()]
    return _identify(data, expected, actual, config, "dish identification")


@_guarded
def get_assert_ingredients(output: Any, context: Any) -> dict[str, Any]:
    """Ingredient identification/completeness: expected ingredients vs returned ingredient names."""
    data, variables, config = _prepare(output, context)
    expected = _expected_names(variables, "expected_ingredients")
    actual = [str(ing.get("name", "")) for ing in _iter_ingredients(data)]
    actual = [name for name in actual if name.strip()]
    return _identify(data, expected, actual, config, "ingredient identification")
