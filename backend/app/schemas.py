from enum import StrEnum

from pydantic import BaseModel, Field


class NutritionValues(BaseModel):
    """Nutrition figures, always expressed per 100 g so they scale by weight."""

    calories: float = Field(ge=0.0)
    protein_g: float = Field(ge=0.0)
    carbs_g: float = Field(ge=0.0)
    fat_g: float = Field(ge=0.0)


class FoodState(StrEnum):
    """Preparation state of a recognized food."""

    RAW = "raw"
    COOKED = "cooked"
    DRIED = "dried"
    CANNED = "canned"
    UNKNOWN = "unknown"


class MatchStatus(StrEnum):
    """Outcome of looking up an ingredient in USDA FoodData Central."""

    MATCHED = "matched"
    UNMATCHED = "unmatched"


class RecognizedIngredient(BaseModel):
    """An ingredient the vision agent recognized in the photo."""

    name: str
    food_state: FoodState = FoodState.UNKNOWN
    # Rough weight estimate; photos make precise portions impossible to judge. The confidence
    # fields are kept separate: one for what the food is, one for how sure the portion is.
    estimated_weight_g: float = Field(gt=0.0)
    identification_confidence: float = Field(ge=0.0, le=1.0)
    portion_confidence: float = Field(ge=0.0, le=1.0)
    # The agent's own best estimate of the food's nutrition per 100 g. It is an estimate the user
    # may correct; null when the agent cannot reasonably estimate the food.
    nutrition_per_100g: NutritionValues | None = None


class RecognizedDish(BaseModel):
    name: str
    ingredients: list[RecognizedIngredient]


class AgentOutput(BaseModel):
    """Structured output the vision agent must produce."""

    # Whether the image actually contains identifiable food. When false, the analysis stops and
    # `dishes` is empty; `rejection_reason` explains why the image was rejected.
    is_food_image: bool = True
    rejection_reason: str | None = None
    dishes: list[RecognizedDish] = Field(default_factory=list)


class AnalyzedIngredient(BaseModel):
    """A recognized ingredient as returned by the analyze endpoint.

    It carries the vision agent's full initial analysis: the name, preparation state, estimated
    weight, confidences, and the agent's own nutrition estimate. The estimate is preserved as-is —
    the client never replaces or overrides it on load. USDA matching happens later, only when the
    user adds or renames an ingredient.
    """

    name: str
    food_state: FoodState = FoodState.UNKNOWN
    estimated_weight_g: float
    identification_confidence: float
    portion_confidence: float
    # Deprecated: kept equal to identification_confidence for API compatibility.
    confidence: float
    # The agent's nutrition estimate per 100 g, preserved verbatim (null when not estimated).
    nutrition_per_100g: NutritionValues | None = None
    # Where the nutrition came from. "Gemini estimate" for the agent's estimate; other sources are
    # set client-side (USDA match or manual entry).
    nutrition_source: str | None = None


class AnalyzedDish(BaseModel):
    name: str
    ingredients: list[AnalyzedIngredient]


class AnalysisResult(BaseModel):
    filename: str
    content_type: str
    dishes: list[AnalyzedDish]


class USDAFoodMatch(BaseModel):
    """A single USDA FoodData Central entry selected for an ingredient."""

    fdc_id: int
    description: str
    data_type: str | None = None
    nutrition_per_100g: NutritionValues | None = None


class IngredientLookupRequest(BaseModel):
    """A lookup request for one ingredient (added, edited, or originally recognized)."""

    name: str = Field(min_length=1)
    food_state: FoodState = FoodState.UNKNOWN


class IngredientLookupResult(BaseModel):
    """The USDA lookup outcome for a single ingredient.

    ``matched`` carries the selected food and its per-100 g nutrition; ``unmatched`` means no
    suitable entry was found and the client should let the user enter nutrition manually.
    """

    status: MatchStatus
    match: USDAFoodMatch | None = None
