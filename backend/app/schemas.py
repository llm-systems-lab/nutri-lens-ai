from enum import StrEnum

from pydantic import BaseModel, Field


class NutritionValues(BaseModel):
    """Nutrition figures. Used both per 100 g and scaled to an ingredient's weight."""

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
    """Outcome of matching an ingredient against USDA FoodData Central."""

    MATCHED = "matched"
    UNMATCHED = "unmatched"
    AMBIGUOUS = "ambiguous"


class RecognizedIngredient(BaseModel):
    """An ingredient the vision agent recognized in the photo."""

    name: str
    food_state: FoodState = FoodState.UNKNOWN
    # Rough weight estimate; photos make precise portions impossible to judge. The confidence
    # fields are kept separate: one for what the food is, one for how sure the portion is.
    estimated_weight_g: float = Field(gt=0.0)
    identification_confidence: float = Field(ge=0.0, le=1.0)
    portion_confidence: float = Field(ge=0.0, le=1.0)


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
    """An ingredient enriched with the matched USDA entry and deterministic nutrition."""

    name: str
    food_state: FoodState
    estimated_weight_g: float
    identification_confidence: float
    portion_confidence: float
    # Deprecated: kept equal to identification_confidence for API compatibility.
    confidence: float
    match_status: MatchStatus = MatchStatus.UNMATCHED
    matched_fdc_id: int | None = None
    matched_description: str | None = None
    nutrition_source: str | None = None
    nutrition_per_100g: NutritionValues | None = None
    nutrition: NutritionValues | None = None


class AnalyzedDish(BaseModel):
    name: str
    ingredients: list[AnalyzedIngredient]
    nutrition: NutritionValues
    # True when at least one ingredient has no nutrition data; totals are then incomplete.
    is_partial: bool = False
    missing_ingredients: list[str] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    filename: str
    content_type: str
    dishes: list[AnalyzedDish]
    nutrition: NutritionValues
    # True when any dish is partial; totals exclude the missing ingredients.
    is_partial: bool = False
    missing_ingredients: list[str] = Field(default_factory=list)
