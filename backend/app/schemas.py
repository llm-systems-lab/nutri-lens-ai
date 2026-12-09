from pydantic import BaseModel, Field


class NutritionValues(BaseModel):
    """Nutrition figures. Used both per 100 g and scaled to an ingredient's weight."""

    calories: float = Field(ge=0.0)
    protein_g: float = Field(ge=0.0)
    carbs_g: float = Field(ge=0.0)
    fat_g: float = Field(ge=0.0)


class RecognizedIngredient(BaseModel):
    """An ingredient the vision agent recognized in the photo."""

    name: str
    estimated_weight_g: float = Field(gt=0.0)
    confidence: float = Field(ge=0.0, le=1.0)
    matched_fdc_id: int | None = None


class RecognizedDish(BaseModel):
    name: str
    ingredients: list[RecognizedIngredient]


class AgentOutput(BaseModel):
    """Structured output the vision agent must produce."""

    dishes: list[RecognizedDish]


class AnalyzedIngredient(BaseModel):
    """An ingredient enriched with the matched USDA entry and deterministic nutrition."""

    name: str
    estimated_weight_g: float
    confidence: float
    matched_fdc_id: int | None = None
    matched_description: str | None = None
    nutrition_per_100g: NutritionValues | None = None
    nutrition: NutritionValues | None = None


class AnalyzedDish(BaseModel):
    name: str
    ingredients: list[AnalyzedIngredient]
    nutrition: NutritionValues


class AnalysisResult(BaseModel):
    filename: str
    content_type: str
    dishes: list[AnalyzedDish]
    nutrition: NutritionValues
