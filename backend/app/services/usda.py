from typing import Any

import httpx
from pydantic import BaseModel

from app.schemas import NutritionValues
from app.services.errors import USDAApiError

# USDA FoodData Central nutrient identifiers (values in search results are per 100 g).
NUTRIENT_ENERGY_KCAL = 1008
NUTRIENT_ENERGY_KCAL_ALT = 2047
NUTRIENT_PROTEIN = 1003
NUTRIENT_FAT = 1004
NUTRIENT_CARBS = 1005

DEFAULT_DATA_TYPES = ["Foundation", "SR Legacy"]


class FoodMatch(BaseModel):
    fdc_id: int
    description: str
    nutrition_per_100g: NutritionValues


class USDAClient:
    """Minimal client for the USDA FoodData Central search endpoint."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.nal.usda.gov/fdc/v1",
        client: httpx.Client | None = None,
        timeout: float = 10.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout)

    def search(self, query: str, *, limit: int = 5) -> list[FoodMatch]:
        if not self._api_key:
            raise USDAApiError("USDA API key is not configured.")

        try:
            response = self._client.post(
                f"{self._base_url}/foods/search",
                params={"api_key": self._api_key},
                json={
                    "query": query,
                    "pageSize": limit,
                    "dataType": DEFAULT_DATA_TYPES,
                },
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise USDAApiError(f"USDA request failed: {exc}") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise USDAApiError("USDA returned an invalid response.") from exc

        foods = payload.get("foods") if isinstance(payload, dict) else None
        if not isinstance(foods, list):
            raise USDAApiError("USDA returned an unexpected response shape.")

        return [self._parse_food(food) for food in foods if food.get("fdcId")]

    @staticmethod
    def _parse_food(food: dict[str, Any]) -> FoodMatch:
        nutrients = {
            nutrient.get("nutrientId"): nutrient.get("value")
            for nutrient in food.get("foodNutrients", [])
        }
        calories = nutrients.get(NUTRIENT_ENERGY_KCAL)
        if calories is None:
            calories = nutrients.get(NUTRIENT_ENERGY_KCAL_ALT)
        return FoodMatch(
            fdc_id=int(food["fdcId"]),
            description=str(food.get("description", "")),
            nutrition_per_100g=NutritionValues(
                calories=float(calories or 0.0),
                protein_g=float(nutrients.get(NUTRIENT_PROTEIN) or 0.0),
                carbs_g=float(nutrients.get(NUTRIENT_CARBS) or 0.0),
                fat_g=float(nutrients.get(NUTRIENT_FAT) or 0.0),
            ),
        )
