from typing import Any

import httpx
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from app.schemas import AgentOutput
from app.services import agent as agent_module
from app.services import usda as usda_module
from app.services.agent import FoodVisionAgent
from app.services.errors import AgentError, USDAApiError
from app.services.usda import USDAClient


class _FakeAgent:
    def __init__(self, state: Any) -> None:
        self._state = state

    def invoke(self, _input: Any) -> Any:
        if isinstance(self._state, Exception):
            raise self._state
        return self._state


@pytest.fixture
def spans(monkeypatch: pytest.MonkeyPatch) -> InMemorySpanExporter:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("test")
    monkeypatch.setattr(agent_module, "_tracer", tracer)
    monkeypatch.setattr(usda_module, "_tracer", tracer)
    return exporter


def _output() -> AgentOutput:
    return AgentOutput.model_validate(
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


def _usda_client(payload: object, status_code: int = 200) -> USDAClient:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    transport = httpx.MockTransport(handler)
    return USDAClient(api_key="test-key", client=httpx.Client(transport=transport))


def test_identify_creates_gemini_span(spans: InMemorySpanExporter) -> None:
    response = AIMessage(
        content="",
        usage_metadata={"input_tokens": 120, "output_tokens": 42, "total_tokens": 162},
    )
    agent = FoodVisionAgent(_FakeAgent({"structured_response": _output(), "messages": [response]}))

    agent.identify(b"\x89PNG", "image/png")

    finished = spans.get_finished_spans()
    assert len(finished) == 1
    span = finished[0]
    assert span.name == "gemini.image_analysis"
    assert span.attributes["gen_ai.provider.name"] == "google"
    assert span.attributes["gen_ai.operation.name"] == "image_analysis"
    assert span.attributes["gen_ai.usage.input_tokens"] == 120
    assert span.attributes["gen_ai.usage.output_tokens"] == 42
    assert span.status.status_code is not StatusCode.ERROR


def test_identify_omits_token_attributes_when_usage_unavailable(
    spans: InMemorySpanExporter,
) -> None:
    agent = FoodVisionAgent(_FakeAgent({"structured_response": _output()}))

    agent.identify(b"\x89PNG", "image/png")

    span = spans.get_finished_spans()[0]
    assert "gen_ai.usage.input_tokens" not in span.attributes
    assert "gen_ai.usage.output_tokens" not in span.attributes


def test_extract_usage_uses_latest_message_with_usage() -> None:
    state = {
        "messages": [
            HumanMessage(content="hi"),
            AIMessage(
                content="",
                usage_metadata={"input_tokens": 1, "output_tokens": 2, "total_tokens": 3},
            ),
        ]
    }

    assert FoodVisionAgent._extract_usage(state) == (1, 2)


def test_extract_usage_returns_none_without_metadata() -> None:
    assert FoodVisionAgent._extract_usage({"messages": [HumanMessage(content="hi")]}) is None
    assert FoodVisionAgent._extract_usage({"messages": []}) is None
    assert FoodVisionAgent._extract_usage({}) is None


def test_identify_records_error_when_gemini_call_fails(spans: InMemorySpanExporter) -> None:
    agent = FoodVisionAgent(_FakeAgent(RuntimeError("model down")))

    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")

    span = spans.get_finished_spans()[0]
    assert span.name == "gemini.image_analysis"
    assert span.status.status_code is StatusCode.ERROR
    assert len(span.events) == 1


def test_usda_search_creates_lookup_span(spans: InMemorySpanExporter) -> None:
    _usda_client({"foods": []}).search("chicken")

    finished = spans.get_finished_spans()
    assert len(finished) == 1
    span = finished[0]
    assert span.name == "usda.food_lookup"
    assert span.attributes["operation.name"] == "food_lookup"
    assert span.status.status_code is not StatusCode.ERROR


def test_usda_search_records_error_when_lookup_fails(spans: InMemorySpanExporter) -> None:
    with pytest.raises(USDAApiError):
        _usda_client({}, status_code=500).search("chicken")

    span = spans.get_finished_spans()[0]
    assert span.name == "usda.food_lookup"
    assert span.status.status_code is StatusCode.ERROR
    assert len(span.events) == 1
