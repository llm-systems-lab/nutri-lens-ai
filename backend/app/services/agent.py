import base64
import json
from typing import Any

from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool, tool
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import ValidationError

from app.schemas import AgentOutput
from app.services.errors import AgentError, USDAApiError
from app.services.usda import FoodMatch, USDAClient

SYSTEM_PROMPT = (
    "You are a nutrition vision assistant. Given a photo of a meal, identify each distinct "
    "dish and its visible ingredients.\n\n"
    "For every ingredient:\n"
    "- Give a short, searchable name.\n"
    "- Estimate its weight in grams (a positive number).\n"
    "- Give a confidence score between 0 and 1.\n"
    "- Call the search_food_nutrition tool and set matched_fdc_id to the fdc_id of the best "
    "matching USDA FoodData Central entry. If nothing is a reasonable match, set "
    "matched_fdc_id to null.\n\n"
    "Only describe food that is actually visible, and only report matches returned by the "
    "tool. Do not invent nutrition values."
)


def make_search_tool(
    client: USDAClient, cache: dict[int, FoodMatch]
) -> BaseTool:
    """Build the USDA lookup tool and record every match in ``cache`` for later use."""

    @tool
    def search_food_nutrition(query: str) -> str:
        """Search USDA FoodData Central for a food and return up to 5 matches with
        nutrition values per 100 g (calories, protein, carbs, fat), each with its fdc_id."""
        try:
            matches = client.search(query)
        except USDAApiError as exc:
            return json.dumps({"error": str(exc)})
        for match in matches:
            cache[match.fdc_id] = match
        return json.dumps([match.model_dump() for match in matches])

    return search_food_nutrition


class FoodVisionAgent:
    """Wraps a LangChain tool-calling agent that recognizes food from an image."""

    def __init__(self, agent: Any, cache: dict[int, FoodMatch]) -> None:
        self._agent = agent
        self._cache = cache

    @classmethod
    def create(
        cls, *, usda_client: USDAClient, model_name: str, api_key: str
    ) -> "FoodVisionAgent":
        cache: dict[int, FoodMatch] = {}
        search_tool = make_search_tool(usda_client, cache)
        model = ChatGoogleGenerativeAI(model=model_name, api_key=api_key)
        agent = create_agent(
            model=model,
            tools=[search_tool],
            system_prompt=SYSTEM_PROMPT,
            response_format=ToolStrategy(AgentOutput),
        )
        return cls(agent, cache)

    def identify(self, image: bytes, content_type: str) -> AgentOutput:
        message = HumanMessage(
            content=[
                {"type": "text", "text": "Identify the dishes and ingredients in this meal."},
                {
                    "type": "image",
                    "base64": base64.b64encode(image).decode("ascii"),
                    "mime_type": content_type,
                },
            ]
        )
        try:
            state = self._agent.invoke({"messages": [message]})
        except Exception as exc:  # noqa: BLE001 - surface any model/runtime failure uniformly
            raise AgentError(f"Vision agent failed: {exc}") from exc

        structured = self._extract_structured(state)
        if structured is None:
            raise AgentError("Vision agent did not return a structured result.")
        return structured

    def match(self, fdc_id: int | None) -> FoodMatch | None:
        if fdc_id is None:
            return None
        return self._cache.get(fdc_id)

    @staticmethod
    def _extract_structured(state: Any) -> AgentOutput | None:
        if isinstance(state, dict):
            structured = state.get("structured_response")
        else:
            structured = getattr(state, "structured_response", None)

        if structured is None:
            return None
        if isinstance(structured, AgentOutput):
            return structured
        if isinstance(structured, dict):
            try:
                return AgentOutput.model_validate(structured)
            except ValidationError as exc:
                raise AgentError("Vision agent returned invalid structured output.") from exc
        raise AgentError("Vision agent returned an unexpected structured output type.")
