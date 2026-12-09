from pydantic import BaseModel, Field


class DetectedFood(BaseModel):
    name: str
    confidence: float = Field(ge=0.0, le=1.0)
    calories: float = Field(ge=0.0)


class AnalysisResult(BaseModel):
    filename: str
    content_type: str
    foods: list[DetectedFood]
    total_calories: float = Field(ge=0.0)
