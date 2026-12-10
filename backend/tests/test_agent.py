import json
from typing import Any

import pytest

from app.schemas import AgentOutput, FoodState, MatchStatus, NutritionValues
from app.services.agent import FoodVisionAgent, make_search_tool
from app.services.errors import AgentError, USDAApiError
from app.services.matching import MatchDecision
from app.services.usda import FoodMatch, USDAClient


def _decision(status: MatchStatus, fdc_id: int | None = None) -> MatchDecision:
    match = None
    if fdc_id is not None:
        match = FoodMatch(
            fdc_id=fdc_id,
            description="Chicken breast, roasted",
            data_type="SR Legacy",
            nutrition_per_100g=NutritionValues(
                calories=165.0, protein_g=31.0, carbs_g=0.0, fat_g=3.6
            ),
        )
    return MatchDecision(status=status, query="chicken", match=match)


class FakeMatcher:
    def __init__(
        self, decision: MatchDecision | None = None, error: Exception | None = None
    ) -> None:
        self._decision = decision
        self._error = error
        self.calls: list[tuple[str, str]] = []

    def match(self, name: str, state: str | None = None) -> MatchDecision:
        self.calls.append((name, str(state)))
        if self._error is not None:
            raise self._error
        assert self._decision is not None
        return self._decision


class FakeAgent:
    def __init__(self, state: Any) -> None:
        self._state = state

    def invoke(self, _input: Any) -> Any:
        if isinstance(self._state, Exception):
            raise self._state
        return self._state


def test_search_tool_returns_match_decision_json() -> None:
    matcher = FakeMatcher(_decision(MatchStatus.MATCHED, fdc_id=171477))
    tool = make_search_tool(matcher)

    payload = json.loads(tool.invoke({"query": "chicken", "state": "cooked"}))

    assert payload["status"] == "matched"
    assert payload["match"]["fdc_id"] == 171477
    assert matcher.calls == [("chicken", "cooked")]


def test_search_tool_returns_error_json_on_api_failure() -> None:
    tool = make_search_tool(FakeMatcher(error=USDAApiError("boom")))

    payload = json.loads(tool.invoke({"query": "chicken"}))

    assert "error" in payload


def test_resolve_delegates_to_matcher() -> None:
    matcher = FakeMatcher(_decision(MatchStatus.AMBIGUOUS))
    agent = FoodVisionAgent(FakeAgent({"structured_response": None}), matcher)

    decision = agent.resolve("chicken", "cooked")

    assert decision.status is MatchStatus.AMBIGUOUS
    assert matcher.calls == [("chicken", "cooked")]


def test_identify_returns_agent_output() -> None:
    output = AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Chicken salad",
                    "ingredients": [
                        {
                            "name": "chicken breast",
                            "food_state": "cooked",
                            "estimated_weight_g": 150,
                            "identification_confidence": 0.95,
                            "portion_confidence": 0.4,
                        }
                    ],
                }
            ]
        }
    )
    agent = FoodVisionAgent(FakeAgent({"structured_response": output}), FakeMatcher())

    result = agent.identify(b"\x89PNG", "image/png")

    assert result == output
    assert result.dishes[0].ingredients[0].food_state is FoodState.COOKED


def test_identify_accepts_dict_structured_output() -> None:
    output = {
        "dishes": [
            {
                "name": "Salad",
                "ingredients": [
                    {
                        "name": "lettuce",
                        "food_state": "raw",
                        "estimated_weight_g": 50,
                        "identification_confidence": 0.6,
                        "portion_confidence": 0.2,
                    }
                ],
            }
        ]
    }
    agent = FoodVisionAgent(FakeAgent({"structured_response": output}), FakeMatcher())

    result = agent.identify(b"\x89PNG", "image/png")

    assert isinstance(result, AgentOutput)
    assert result.dishes[0].ingredients[0].name == "lettuce"


def test_identify_returns_non_food_rejection() -> None:
    output = AgentOutput(is_food_image=False, rejection_reason="No food here", dishes=[])
    agent = FoodVisionAgent(FakeAgent({"structured_response": output}), FakeMatcher())

    result = agent.identify(b"\x89PNG", "image/png")

    assert result.is_food_image is False
    assert result.rejection_reason == "No food here"


def test_identify_accepts_dict_rejection_output() -> None:
    output = {"is_food_image": False, "rejection_reason": "Not food", "dishes": []}
    agent = FoodVisionAgent(FakeAgent({"structured_response": output}), FakeMatcher())

    result = agent.identify(b"\x89PNG", "image/png")

    assert isinstance(result, AgentOutput)
    assert result.is_food_image is False
    assert result.rejection_reason == "Not food"


def test_identify_raises_when_no_structured_output() -> None:
    agent = FoodVisionAgent(FakeAgent({"messages": []}), FakeMatcher())
    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")


def test_identify_raises_on_invalid_structured_output() -> None:
    agent = FoodVisionAgent(
        FakeAgent({"structured_response": {"dishes": [{"name": "x"}]}}), FakeMatcher()
    )
    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")


def test_identify_raises_when_agent_invocation_fails() -> None:
    agent = FoodVisionAgent(FakeAgent(RuntimeError("model down")), FakeMatcher())
    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")


def test_create_builds_agent_with_gemini_model_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from langchain_google_genai import ChatGoogleGenerativeAI as RealChatModel

    captured: dict[str, Any] = {}

    class SpyChatModel(RealChatModel):
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)
            super().__init__(**kwargs)

    monkeypatch.setattr("app.services.agent.ChatGoogleGenerativeAI", SpyChatModel)

    agent = FoodVisionAgent.create(
        usda_client=USDAClient(api_key="dummy"),
        model_name="gemini-2.5-flash",
        api_key="test-key",
    )

    assert captured == {"model": "gemini-2.5-flash", "api_key": "test-key"}
    assert agent._agent is not None
