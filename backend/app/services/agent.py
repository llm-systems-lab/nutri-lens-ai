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
from app.services.matching import FoodMatcher, MatchDecision
from app.services.selection import CandidateSelector, DishSelection, IngredientCandidates
from app.services.usda import AMBIGUOUS_MARGIN, MIN_MATCH_SCORE, FoodMatch, USDAClient

SYSTEM_PROMPT = (
    "You are a nutrition vision assistant. First decide whether the photo contains "
    "identifiable food, then identify each distinct dish and its visible ingredients.\n\n"
    "Accept images containing identifiable food, including:\n"
    "- Prepared meals and dishes.\n"
    "- Raw meat, fish, and seafood.\n"
    "- Fruits, vegetables, and other edible ingredients.\n"
    "- Packaged food when the actual food product is identifiable.\n\n"
    "Reject images that contain no identifiable food, including:\n"
    "- Animals (including live chickens).\n"
    "- People, vehicles, buildings, or landscapes.\n"
    "- Empty or unrelated images.\n"
    "- Objects that are not food.\n\n"
    "Important:\n"
    "- Raw meat is valid food; a living animal is not.\n"
    "- Do not reject a valid food image just because people or other objects are visible in the "
    "background.\n"
    "- If food cannot be reliably identified, reject rather than inventing ingredients.\n\n"
    "Set is_food_image to true only when identifiable food is present. When it is false, return "
    "an empty dishes list and a short, user-friendly rejection_reason. When it is true, leave "
    "rejection_reason null.\n\n"
    "For every ingredient:\n"
    "- Give a short, searchable name.\n"
    "- Classify its preparation state as exactly one of: raw, cooked, dried, canned, unknown.\n"
    "- Estimate its weight in grams. Portions in photos are hard to judge, so treat this as a "
    "rough estimate and never claim precise weights.\n"
    "- Give identification_confidence (0-1): how sure you are about what the food is.\n"
    "- Give portion_confidence (0-1): how sure you are about the estimated weight. Use a low "
    "value when the portion is hard to judge.\n\n"
    "You may call the search_food_nutrition tool to check how a food is described in USDA "
    "FoodData Central, but the backend performs the final match. Only describe food that is "
    "actually visible, and never invent nutrition values."
)


def make_search_tool(matcher: FoodMatcher) -> BaseTool:
    """Build the USDA lookup tool. It returns the deterministic match decision."""

    @tool
    def search_food_nutrition(query: str, state: str = "unknown") -> str:
        """Look up a food in USDA FoodData Central. Returns the match status (matched,
        unmatched, or ambiguous), the best non-nutrition match if any, and ranked candidates
        with nutrition per 100 g. Pass the preparation state (raw, cooked, dried, canned, or
        unknown)."""
        try:
            decision = matcher.match(query, state)
        except USDAApiError as exc:
            return json.dumps({"error": str(exc)})
        return json.dumps(decision.model_dump(mode="json"))

    return search_food_nutrition


class FoodVisionAgent:
    """Wraps a LangChain tool-calling agent that recognizes food from an image."""

    def __init__(
        self, agent: Any, matcher: FoodMatcher, selector: CandidateSelector | None = None
    ) -> None:
        self._agent = agent
        self._matcher = matcher
        self._selector = selector

    @classmethod
    def create(
        cls,
        *,
        usda_client: USDAClient,
        model_name: str,
        api_key: str,
        min_score: float = MIN_MATCH_SCORE,
        ambiguous_margin: float = AMBIGUOUS_MARGIN,
    ) -> "FoodVisionAgent":
        matcher = FoodMatcher(
            usda_client, min_score=min_score, ambiguous_margin=ambiguous_margin
        )
        search_tool = make_search_tool(matcher)
        model = ChatGoogleGenerativeAI(model=model_name, api_key=api_key)
        agent = create_agent(
            model=model,
            tools=[search_tool],
            system_prompt=SYSTEM_PROMPT,
            response_format=ToolStrategy(AgentOutput),
        )
        selector = CandidateSelector.create(model_name=model_name, api_key=api_key)
        return cls(agent, matcher, selector)

    def identify(self, image: bytes, content_type: str) -> AgentOutput:
        message = HumanMessage(
            content=[
                {
                    "type": "text",
                    "text": (
                        "Analyze this image. If it contains food, identify the dishes and "
                        "ingredients; otherwise reject it."
                    ),
                },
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

    def resolve(self, name: str, state: str | None = None) -> MatchDecision:
        """Deterministically match a recognized ingredient against USDA data."""
        return self._matcher.match(name, state)

    def retrieve(self, name: str, state: str | None = None) -> list[FoodMatch]:
        """Retrieve the deduplicated USDA candidate pool for an ingredient."""
        return self._matcher.retrieve(name, state)

    def decide_from_candidates(
        self, name: str, state: str | None, candidates: list[FoodMatch]
    ) -> MatchDecision:
        """Apply the deterministic decision logic to an already-retrieved candidate pool."""
        return self._matcher.decide_from_candidates(name, state, candidates)

    def select_candidates(
        self,
        dish_name: str,
        ingredients: list[IngredientCandidates],
        *,
        image: bytes | None = None,
        content_type: str | None = None,
    ) -> DishSelection | None:
        """LLM selection of one candidate per ingredient; None when no selector is configured."""
        if self._selector is None:
            return None
        return self._selector.select(
            dish_name, ingredients, image=image, content_type=content_type
        )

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
