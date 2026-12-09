import json
from typing import Any

import pytest

from app.schemas import AgentOutput, NutritionValues
from app.services.agent import FoodVisionAgent, make_search_tool
from app.services.errors import AgentError, USDAApiError
from app.services.usda import FoodMatch


def _match(
    fdc_id: int = 1, description: str = "Chicken breast", calories: float = 165.0
) -> FoodMatch:
    return FoodMatch(
        fdc_id=fdc_id,
        description=description,
        nutrition_per_100g=NutritionValues(
            calories=calories, protein_g=31.0, carbs_g=0.0, fat_g=3.6
        ),
    )


class FakeUSDAClient:
    def __init__(
        self, matches: list[FoodMatch] | None = None, error: Exception | None = None
    ) -> None:
        self._matches = matches or []
        self._error = error

    def search(self, query: str, *, limit: int = 5) -> list[FoodMatch]:
        if self._error is not None:
            raise self._error
        return self._matches


class FakeAgent:
    def __init__(self, state: Any) -> None:
        self._state = state

    def invoke(self, _input: Any) -> Any:
        if isinstance(self._state, Exception):
            raise self._state
        return self._state


def test_search_tool_caches_matches_and_returns_json() -> None:
    cache: dict[int, FoodMatch] = {}
    tool = make_search_tool(FakeUSDAClient(matches=[_match(171477)]), cache)

    payload = json.loads(tool.invoke({"query": "chicken"}))

    assert payload[0]["fdc_id"] == 171477
    assert cache[171477].description == "Chicken breast"


def test_search_tool_returns_error_json_on_api_failure() -> None:
    cache: dict[int, FoodMatch] = {}
    tool = make_search_tool(FakeUSDAClient(error=USDAApiError("boom")), cache)

    payload = json.loads(tool.invoke({"query": "chicken"}))

    assert "error" in payload
    assert cache == {}


def test_identify_returns_agent_output_and_exposes_matches() -> None:
    output = AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Chicken salad",
                    "ingredients": [
                        {
                            "name": "chicken breast",
                            "estimated_weight_g": 150,
                            "confidence": 0.9,
                            "matched_fdc_id": 171477,
                        }
                    ],
                }
            ]
        }
    )
    agent = FoodVisionAgent(FakeAgent({"structured_response": output}), {171477: _match(171477)})

    result = agent.identify(b"\x89PNG", "image/png")

    assert result == output
    assert agent.match(171477).fdc_id == 171477


def test_identify_accepts_dict_structured_output() -> None:
    output = {
        "dishes": [
            {
                "name": "Salad",
                "ingredients": [
                    {
                        "name": "lettuce",
                        "estimated_weight_g": 50,
                        "confidence": 0.5,
                        "matched_fdc_id": None,
                    }
                ],
            }
        ]
    }
    agent = FoodVisionAgent(FakeAgent({"structured_response": output}), {})

    result = agent.identify(b"\x89PNG", "image/png")

    assert isinstance(result, AgentOutput)
    assert result.dishes[0].ingredients[0].name == "lettuce"


def test_identify_raises_when_no_structured_output() -> None:
    agent = FoodVisionAgent(FakeAgent({"messages": []}), {})
    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")


def test_identify_raises_on_invalid_structured_output() -> None:
    agent = FoodVisionAgent(FakeAgent({"structured_response": {"dishes": [{"name": "x"}]}}), {})
    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")


def test_identify_raises_when_agent_invocation_fails() -> None:
    agent = FoodVisionAgent(FakeAgent(RuntimeError("model down")), {})
    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")
