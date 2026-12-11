import type { AnalyzedIngredient, FoodState, MatchStatus } from "../api";

export const FOOD_STATE_LABEL: Record<FoodState, string> = {
  raw: "Raw",
  cooked: "Cooked",
  dried: "Dried",
  canned: "Canned",
  // Never render a broken "State?" prompt; an unset state reads as "Unspecified" and can be
  // changed with the state selector in the ingredient editor.
  unknown: "Unspecified",
};

/** Selectable preparation states, in display order. */
export const FOOD_STATE_OPTIONS: { value: FoodState; label: string }[] = [
  { value: "unknown", label: FOOD_STATE_LABEL.unknown },
  { value: "raw", label: FOOD_STATE_LABEL.raw },
  { value: "cooked", label: FOOD_STATE_LABEL.cooked },
  { value: "dried", label: FOOD_STATE_LABEL.dried },
  { value: "canned", label: FOOD_STATE_LABEL.canned },
];

/** Preparation state used for a newly added ingredient until the user picks one. */
export const DEFAULT_FOOD_STATE: FoodState = "unknown";

export function ingredientStatus(ingredient: AnalyzedIngredient): MatchStatus {
  if (ingredient.match_status) return ingredient.match_status;
  return ingredient.matched_fdc_id ? "matched" : "unmatched";
}
