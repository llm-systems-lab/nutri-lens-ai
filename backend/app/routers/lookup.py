import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool

from app.dependencies import get_matcher
from app.schemas import (
    IngredientLookupRequest,
    IngredientLookupResult,
    MatchStatus,
    USDAFoodMatch,
)
from app.services.errors import USDAApiError
from app.services.matching import FoodMatcher

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["usda"])


@router.post("/usda/lookup", response_model=IngredientLookupResult)
async def lookup_ingredient(
    request: IngredientLookupRequest,
    matcher: Annotated[FoodMatcher, Depends(get_matcher)],
) -> IngredientLookupResult:
    """Look up a single ingredient in USDA FoodData Central.

    Called by the client whenever an ingredient is added or its name changes. Returns the best
    suitable food with its per-100 g nutrition, or ``unmatched`` when nothing suitable is found (so
    the user can enter nutrition manually).
    """
    try:
        decision = await run_in_threadpool(matcher.match, request.name, request.food_state)
    except USDAApiError as exc:
        # Log the detail server-side only: USDA errors embed the request URL, which carries the
        # USDA API key as a query parameter, so it must never reach the client.
        logger.warning("USDA lookup failed for %r: %s", request.name, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="USDA lookup failed.",
        ) from exc

    if decision.status is MatchStatus.MATCHED and decision.match is not None:
        match = decision.match
        return IngredientLookupResult(
            status=MatchStatus.MATCHED,
            match=USDAFoodMatch(
                fdc_id=match.fdc_id,
                description=match.description,
                data_type=match.data_type,
                nutrition_per_100g=match.nutrition_per_100g,
            ),
        )

    return IngredientLookupResult(status=MatchStatus.UNMATCHED, match=None)
