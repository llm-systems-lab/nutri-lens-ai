import type { AnalyzedIngredient, FoodState, MatchStatus } from "../api";

export const FOOD_STATE_LABEL: Record<FoodState, string> = {
  raw: "Raw",
  cooked: "Cooked",
  dried: "Dried",
  canned: "Canned",
  unknown: "State?",
};

export function ingredientStatus(ingredient: AnalyzedIngredient): MatchStatus {
  if (ingredient.match_status) return ingredient.match_status;
  return ingredient.matched_fdc_id ? "matched" : "unmatched";
}
