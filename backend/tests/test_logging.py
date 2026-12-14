import logging
from typing import Any

import httpx
import pytest
from opentelemetry.instrumentation.logging.handler import LoggingHandler
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace import TracerProvider

from app import logging_setup
from app.schemas import AgentOutput
from app.services.agent import FoodVisionAgent
from app.services.analysis import NutritionAnalyzer
from app.services.errors import AgentError, USDAApiError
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
        if isinstance(self._state, Exception):
            raise self._state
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


def _usda_client(payload: object, status_code: int = 200) -> USDAClient:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=payload)

    return USDAClient(
        api_key="test-key", client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def _events(records: list[logging.LogRecord], event: str) -> list[logging.LogRecord]:
    return [record for record in records if record.__dict__.get("event") == event]


@pytest.fixture
def configured_logging() -> Any:
    root = logging.getLogger()
    before_handlers = list(root.handlers)
    app_logger = logging.getLogger("app")
    before_level = app_logger.level

    provider = logging_setup.configure_logging()
    yield root, before_handlers, provider

    for handler in list(root.handlers):
        if handler not in before_handlers:
            root.removeHandler(handler)
            handler.close()
    app_logger.setLevel(before_level)
    provider.shutdown()


def test_logs_endpoint_appends_signal_path_once() -> None:
    assert (
        logging_setup._logs_endpoint("https://example.betterstackdata.com")
        == "https://example.betterstackdata.com/v1/logs"
    )
    assert (
        logging_setup._logs_endpoint("https://example.betterstackdata.com/")
        == "https://example.betterstackdata.com/v1/logs"
    )
    assert logging_setup._logs_endpoint("") is None


def test_configure_logging_attaches_single_handler_and_is_idempotent(
    configured_logging: Any,
) -> None:
    root, before_handlers, provider = configured_logging

    added = [handler for handler in root.handlers if handler not in before_handlers]
    assert len(added) == 1
    assert isinstance(added[0], LoggingHandler)
    assert isinstance(provider, LoggerProvider)

    # A second configuration must not attach a duplicate handler.
    second = logging_setup.configure_logging()
    try:
        added_again = [handler for handler in root.handlers if handler not in before_handlers]
        assert len(added_again) == 1
    finally:
        second.shutdown()


def test_logging_handler_preserves_trace_correlation() -> None:
    exporter = InMemoryLogRecordExporter()
    provider = LoggerProvider()
    provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
    handler = LoggingHandler(level=logging.NOTSET, logger_provider=provider)

    logger = logging.getLogger("test.correlation")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    try:
        tracer = TracerProvider().get_tracer("test")
        with tracer.start_as_current_span("op") as span:
            logger.info("hello")

        records = exporter.get_finished_logs()
        assert len(records) == 1
        log_record = records[0].log_record
        context = span.get_span_context()
        assert log_record.trace_id == context.trace_id
        assert log_record.span_id == context.span_id
        assert log_record.body == "hello"
    finally:
        logger.removeHandler(handler)
        provider.shutdown()


def test_analysis_success_emits_single_structured_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    analyzer = NutritionAnalyzer(_StubVisionAgent(_output()))

    analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    matches = _events(caplog.records, "analysis.success")
    assert len(matches) == 1
    assert matches[0].__dict__["analysis.dish.count"] == 1


def test_analysis_failure_emits_structured_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    analyzer = NutritionAnalyzer(_StubVisionAgent(AgentError("boom")))

    with pytest.raises(AgentError):
        analyzer.analyze(image=b"x", content_type="image/png", filename="meal.png")

    matches = _events(caplog.records, "analysis.failure")
    assert len(matches) == 1
    assert matches[0].__dict__["error.type"] == "AgentError"


def test_gemini_success_logs_token_usage(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    from langchain_core.messages import AIMessage

    state = {
        "structured_response": _output(),
        "messages": [
            AIMessage(
                content="",
                usage_metadata={"input_tokens": 12, "output_tokens": 3, "total_tokens": 15},
            )
        ],
    }
    agent = FoodVisionAgent(_FakeLangChainAgent(state))

    agent.identify(b"\x89PNG", "image/png")

    matches = _events(caplog.records, "gemini.success")
    assert len(matches) == 1
    assert matches[0].__dict__["gen_ai.usage.input_tokens"] == 12
    assert matches[0].__dict__["gen_ai.usage.output_tokens"] == 3


def test_gemini_failure_emits_structured_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    agent = FoodVisionAgent(_FakeLangChainAgent(RuntimeError("model down")))

    with pytest.raises(AgentError):
        agent.identify(b"\x89PNG", "image/png")

    matches = _events(caplog.records, "gemini.failure")
    assert len(matches) == 1
    assert matches[0].__dict__["error.type"] == "RuntimeError"


def test_usda_success_emits_structured_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)

    _usda_client({"foods": []}).search("chicken")

    matches = _events(caplog.records, "usda.lookup.success")
    assert len(matches) == 1


def test_usda_failure_emits_structured_log_without_sensitive_data(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)

    with pytest.raises(USDAApiError):
        _usda_client({}, status_code=500).search("secret ingredient")

    matches = _events(caplog.records, "usda.lookup.failure")
    assert len(matches) == 1
    record = matches[0]
    assert record.__dict__["error.type"] == "USDAApiError"
    # The query and the API-key-bearing URL must never be logged.
    assert "secret ingredient" not in record.getMessage()
    assert "query" not in record.__dict__
    assert "api_key" not in record.getMessage()
