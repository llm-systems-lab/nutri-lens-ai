from typing import Any

import httpx
import pytest
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader

from app import metrics as metrics_module
from app.schemas import AgentOutput
from app.services.agent import FoodVisionAgent
from app.services.analysis import NutritionAnalyzer
from app.services.errors import AgentError
from app.services.usda import USDAClient


class _StubVisionAgent:
    def __init__(self, output: AgentOutput | Exception) -> None:
        self._output = output

    def identify(self, _image: bytes, _content_type: str) -> AgentOutput:
        if isinstance(self._output, Exception):
            raise self._output
        return self._output


class _FakeLangChainAgent:
    def __init__(self, state: Any) -> None:
        self._state = state

    def invoke(self, _input: Any) -> Any:
        return self._state


def _output() -> AgentOutput:
    return AgentOutput.model_validate(
        {
            "dishes": [
                {
                    "name": "Salad",
                    "ingredients": [
                        {
                            "name": "lettuce",
                            "food_state": "raw",
                            "estimated_weight_g": 50,
                            "identification_confidence": 0.7,
                            "portion_confidence": 0.3,
                        }
                    ],
                }
            ]
        }
    )


@pytest.fixture
def reader(monkeypatch: pytest.MonkeyPatch) -> InMemoryMetricReader:
    metric_reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[metric_reader])
    meter = provider.get_meter("test")
    monkeypatch.setattr(
        metrics_module, "analysis_requests", meter.create_counter("analysis.requests")
    )
    monkeypatch.setattr(metrics_module, "analysis_errors", meter.create_counter("analysis.errors"))
    monkeypatch.setattr(
        metrics_module, "analysis_duration", meter.create_histogram("analysis.duration", unit="s")
    )
    monkeypatch.setattr(
        metrics_module, "gemini_duration", meter.create_histogram("gemini.duration", unit="s")
    )
    monkeypatch.setattr(
        metrics_module,
        "usda_lookup_duration",
        meter.create_histogram("usda.lookup.duration", unit="s"),
    )
    return metric_reader


def _metrics(reader: InMemoryMetricReader) -> dict[str, Any]:
    collected: dict[str, Any] = {}
    data = reader.get_metrics_data()
    for resource_metrics in data.resource_metrics:
        for scope_metrics in resource_metrics.scope_metrics:
            for metric in scope_metrics.metrics:
                collected[metric.name] = metric
    return collected


def _sum(metric: Any) -> float:
    return sum(point.value for point in metric.data.data_points)


def _count(metric: Any) -> int:
    return sum(point.count for point in metric.data.data_points)


def _usda_client(payload: object, status_code: int = 200) -> USDAClient:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    return USDAClient(
        api_key="test-key", client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def test_metrics_endpoint_appends_signal_path_once() -> None:
    assert (
        metrics_module._metrics_endpoint("http://localhost:4318")
        == "http://localhost:4318/v1/metrics"
    )
    assert (
        metrics_module._metrics_endpoint("http://localhost:4318/")
        == "http://localhost:4318/v1/metrics"
    )
    assert metrics_module._metrics_endpoint("") is None


def test_successful_analysis_records_request_and_duration(reader: InMemoryMetricReader) -> None:
    analyzer = NutritionAnalyzer(_StubVisionAgent(_output()))

    analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    collected = _metrics(reader)
    assert _sum(collected["analysis.requests"]) == 1
    assert _count(collected["analysis.duration"]) == 1
    assert "analysis.errors" not in collected


def test_failed_analysis_records_error_only_on_failure(reader: InMemoryMetricReader) -> None:
    analyzer = NutritionAnalyzer(_StubVisionAgent(AgentError("boom")))

    with pytest.raises(AgentError):
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    collected = _metrics(reader)
    assert _sum(collected["analysis.requests"]) == 1
    assert _sum(collected["analysis.errors"]) == 1
    point = collected["analysis.errors"].data.data_points[0]
    assert point.attributes["error.type"] == "AgentError"


def test_gemini_duration_is_recorded(reader: InMemoryMetricReader) -> None:
    agent = FoodVisionAgent(_FakeLangChainAgent({"structured_response": _output()}))

    agent.identify(b"\x89PNG", "image/png")

    collected = _metrics(reader)
    assert _count(collected["gemini.duration"]) == 1


def test_usda_lookup_duration_is_recorded(reader: InMemoryMetricReader) -> None:
    _usda_client({"foods": []}).search("chicken")

    collected = _metrics(reader)
    assert _count(collected["usda.lookup.duration"]) == 1
