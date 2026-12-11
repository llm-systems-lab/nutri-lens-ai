import base64
import json
from typing import Any

from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, ValidationError

from app.schemas import FoodState, NutritionValues
from app.services.errors import SelectionError

SELECTION_SYSTEM_PROMPT = (
    "You are a nutrition data assistant selecting USDA FoodData Central candidates for the "
    "ingredients of a single dish.\n\n"
    "For each ingredient you receive its name, preparation state, estimated weight, and a list "
    "of candidate foods (each with an FDC ID, description, data type, and nutrition per 100 g).\n"
    "The dish photo may be attached as additional context.\n\n"
    "Choose the single best candidate per ingredient by food identity, preparation state, and "
    "the dish context. Rules:\n"
    "- Select ONLY from the supplied candidate FDC IDs. Never invent an FDC ID.\n"
    "- Return null (selected_fdc_id = null) when no supplied candidate is a suitable match.\n"
    "- Do not force a match when the candidates are ambiguous or clearly a different food.\n"
    "- Never fabricate nutrition values; they are taken from the selected candidate.\n"
    "Return one selection per ingredient index."
)


class CandidateOption(BaseModel):
    fdc_id: int
    description: str
    data_type: str | None = None
    nutrition_per_100g: NutritionValues | None = None


class IngredientCandidates(BaseModel):
    """One ingredient plus the USDA candidates retrieved for it."""

    index: int
    name: str
    food_state: FoodState
    estimated_weight_g: float
    candidates: list[CandidateOption]


class CandidateSelection(BaseModel):
    ingredient_index: int
    selected_fdc_id: int | None = None


class DishSelection(BaseModel):
    """Structured output: one selection per ingredient, aligned by ``ingredient_index``."""

    selections: list[CandidateSelection]


class CandidateSelector:
    """LLM stage that selects one USDA candidate per ingredient, in a single call per dish."""

    def __init__(self, runnable: Any) -> None:
        self._runnable = runnable

    @classmethod
    def create(cls, *, model_name: str, api_key: str) -> "CandidateSelector":
        model = ChatGoogleGenerativeAI(model=model_name, api_key=api_key)
        runnable = create_agent(
            model=model,
            tools=[],
            system_prompt=SELECTION_SYSTEM_PROMPT,
            response_format=ToolStrategy(DishSelection),
        )
        return cls(runnable)

    def select(
        self,
        dish_name: str,
        ingredients: list[IngredientCandidates],
        *,
        image: bytes | None = None,
        content_type: str | None = None,
    ) -> DishSelection:
        payload = {
            "dish": dish_name,
            "ingredients": [item.model_dump(mode="json") for item in ingredients],
        }
        content: list[dict[str, Any]] = [{"type": "text", "text": json.dumps(payload)}]
        if image is not None and content_type:
            # Reuse the already-captured photo in this same selection call (no extra model call).
            content.append(
                {
                    "type": "image",
                    "base64": base64.b64encode(image).decode("ascii"),
                    "mime_type": content_type,
                }
            )
        message = HumanMessage(content=content)
        try:
            state = self._runnable.invoke({"messages": [message]})
        except Exception as exc:  # noqa: BLE001 - surface any model/runtime failure uniformly
            raise SelectionError(f"Candidate selection failed: {exc}") from exc

        structured = self._extract(state)
        if structured is None:
            raise SelectionError("Candidate selection returned no structured result.")
        return structured

    @staticmethod
    def _extract(state: Any) -> DishSelection | None:
        if isinstance(state, dict):
            structured = state.get("structured_response")
        else:
            structured = getattr(state, "structured_response", None)

        if structured is None:
            return None
        if isinstance(structured, DishSelection):
            return structured
        if isinstance(structured, dict):
            try:
                return DishSelection.model_validate(structured)
            except ValidationError as exc:
                raise SelectionError("Candidate selection returned invalid output.") from exc
        raise SelectionError("Candidate selection returned an unexpected output type.")
