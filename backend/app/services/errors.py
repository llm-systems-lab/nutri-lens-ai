class AnalysisError(Exception):
    """Base class for analysis failures surfaced to the API layer."""


class AgentError(AnalysisError):
    """The vision agent failed or returned output that could not be used."""


class NotFoodImageError(AnalysisError):
    """The uploaded image does not contain identifiable food, so analysis is skipped."""


class USDAApiError(AnalysisError):
    """The USDA FoodData Central API could not be reached or returned an error."""


class SelectionError(AnalysisError):
    """The LLM candidate-selection stage failed or returned unusable output."""
