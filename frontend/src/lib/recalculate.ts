import type {
  AnalysisResult,
  AnalyzedDish,
  AnalyzedIngredient,
  FoodState,
  IngredientLookupResult,
  NutritionValues,
} from "../api";

/** Practical bounds for an ingredient weight in grams. */
export const MIN_WEIGHT_G = 1;
export const MAX_WEIGHT_G = 5000;
/** Weight used for a newly added ingredient before the user adjusts it. */
export const DEFAULT_WEIGHT_G = 100;

export const MANUAL_SOURCE = "Manual entry";

/** A weight is valid when it is a finite number greater than 0 and within the limit. */
export function isValidWeight(value: number): boolean {
  return Number.isFinite(value) && value > 0 && value <= MAX_WEIGHT_G;
}

/** Nutrition values must be finite and non-negative. */
export function isValidNutrition(value: number): boolean {
  return Number.isFinite(value) && value >= 0;
}

export function zeroNutrition(): NutritionValues {
  return { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 };
}

function round2(value: number): number {
  return Math.round(value * 100) / 100;
}

/** Scale per-100 g nutrition to a weight. Mirrors the backend's deterministic rounding. */
function scale(nutrition: NutritionValues, grams: number): NutritionValues {
  const factor = grams / 100;
  return {
    calories: round2(nutrition.calories * factor),
    protein_g: round2(nutrition.protein_g * factor),
    carbs_g: round2(nutrition.carbs_g * factor),
    fat_g: round2(nutrition.fat_g * factor),
  };
}

function add(left: NutritionValues, right: NutritionValues): NutritionValues {
  return {
    calories: round2(left.calories + right.calories),
    protein_g: round2(left.protein_g + right.protein_g),
    carbs_g: round2(left.carbs_g + right.carbs_g),
    fat_g: round2(left.fat_g + right.fat_g),
  };
}

export function newIngredientId(): string {
  const globalCrypto = globalThis.crypto as { randomUUID?: () => string } | undefined;
  if (globalCrypto?.randomUUID) return globalCrypto.randomUUID();
  return `i_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
}

/**
 * Recompute one ingredient's nutrition from its (unmodified) `nutrition_per_100g` and weight.
 * Ingredients without nutrition keep `nutrition: null` — values are never invented or silently
 * treated as zero.
 */
export function recalcIngredient(
  ingredient: AnalyzedIngredient,
  weightG: number,
): AnalyzedIngredient {
  const next: AnalyzedIngredient = { ...ingredient, estimated_weight_g: weightG };
  if (ingredient.nutrition_per_100g) {
    next.nutrition = scale(ingredient.nutrition_per_100g, weightG);
  }
  return next;
}

/** Recompute a dish's totals from its ingredients, preserving partial/missing semantics. */
export function recalcDish(dish: AnalyzedDish): AnalyzedDish {
  const ingredients = dish.ingredients.map((ingredient) =>
    ingredient.nutrition_per_100g
      ? recalcIngredient(ingredient, ingredient.estimated_weight_g)
      : ingredient,
  );

  let total = zeroNutrition();
  const missing: string[] = [];
  for (const ingredient of ingredients) {
    if (ingredient.nutrition) {
      total = add(total, ingredient.nutrition);
    } else {
      missing.push(ingredient.name || "Unnamed ingredient");
    }
  }

  return {
    ...dish,
    ingredients,
    nutrition: total,
    is_partial: missing.length > 0,
    missing_ingredients: missing,
  };
}

/** Recompute every dish and the overall totals from the current ingredients. */
export function recalcResult(result: AnalysisResult): AnalysisResult {
  const dishes = result.dishes.map(recalcDish);

  let total = zeroNutrition();
  const missing: string[] = [];
  for (const dish of dishes) {
    total = add(total, dish.nutrition ?? zeroNutrition());
    for (const name of dish.missing_ingredients ?? []) {
      if (!missing.includes(name)) missing.push(name);
    }
  }

  return {
    ...result,
    dishes,
    nutrition: total,
    is_partial: missing.length > 0,
    missing_ingredients: missing,
  };
}

/** Apply a per-ingredient change by index, then recompute all dependent nutrition. */
function mapIngredient(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
  update: (ingredient: AnalyzedIngredient) => AnalyzedIngredient,
): AnalysisResult {
  const dishes = result.dishes.map((dish, dIndex) => {
    if (dIndex !== dishIndex) return dish;
    return {
      ...dish,
      ingredients: dish.ingredients.map((ingredient, iIndex) =>
        iIndex === ingredientIndex ? update(ingredient) : ingredient,
      ),
    };
  });
  return recalcResult({ ...result, dishes });
}

/** Set an ingredient's weight and recalculate all dependent nutrition. */
export function setIngredientWeight(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
  weightG: number,
): AnalysisResult {
  return mapIngredient(result, dishIndex, ingredientIndex, (ingredient) =>
    recalcIngredient(ingredient, weightG),
  );
}

/** Remove an ingredient and recalculate all dependent nutrition. */
export function removeIngredient(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
): AnalysisResult {
  const dishes = result.dishes.map((dish, dIndex) => {
    if (dIndex !== dishIndex) return dish;
    return {
      ...dish,
      ingredients: dish.ingredients.filter((_, iIndex) => iIndex !== ingredientIndex),
    };
  });
  return recalcResult({ ...result, dishes });
}

/** Append a blank ingredient for the user to name; USDA lookup happens after it is named. */
export function addIngredient(result: AnalysisResult, dishIndex: number): AnalysisResult {
  const ingredient: AnalyzedIngredient = {
    id: newIngredientId(),
    name: "",
    food_state: "unknown",
    estimated_weight_g: DEFAULT_WEIGHT_G,
    match_status: undefined,
    matched_fdc_id: null,
    matched_description: null,
    nutrition_source: null,
    nutrition_per_100g: null,
    nutrition: null,
    manual_nutrition: false,
  };
  const dishes = result.dishes.map((dish, dIndex) =>
    dIndex === dishIndex ? { ...dish, ingredients: [...dish.ingredients, ingredient] } : dish,
  );
  return recalcResult({ ...result, dishes });
}

/**
 * Set an ingredient's name and preparation state, clearing any previous USDA match so it is
 * resolved again. Used when the user edits the name or the state; the parent dish is never
 * touched.
 */
export function updateIngredientDetails(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
  name: string,
  foodState: FoodState,
): AnalysisResult {
  return mapIngredient(result, dishIndex, ingredientIndex, (ingredient) => ({
    ...ingredient,
    name,
    food_state: foodState,
    match_status: undefined,
    matched_fdc_id: null,
    matched_description: null,
    nutrition_source: null,
    nutrition_per_100g: null,
    nutrition: null,
    manual_nutrition: false,
  }));
}

function usdaSource(match: { data_type: string | null }): string {
  return match.data_type
    ? `USDA FoodData Central (${match.data_type})`
    : "USDA FoodData Central";
}

/**
 * Apply a USDA lookup result to the ingredient, but only if it is still the ingredient that was
 * looked up.
 *
 * When `expectedId` is given the target is located by its stable id (so a remove/reindex between
 * trigger and response cannot misapply the result); otherwise it falls back to the captured index
 * guarded by name. A stale or removed target is a no-op.
 */
export function applyLookup(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
  expectedName: string,
  lookup: IngredientLookupResult,
  expectedId?: string,
): AnalysisResult {
  const dish = result.dishes[dishIndex];
  if (!dish) return result;

  let targetIndex = ingredientIndex;
  if (expectedId) {
    targetIndex = dish.ingredients.findIndex((ingredient) => ingredient.id === expectedId);
    if (targetIndex === -1) return result;
    // Also require the name to still match, so a stale response from an earlier rename of the
    // same ingredient cannot overwrite a newer one.
    if (dish.ingredients[targetIndex].name !== expectedName) return result;
  } else {
    const current = dish.ingredients[ingredientIndex];
    if (!current || current.name !== expectedName) return result;
  }

  const match = lookup.match;
  const per100g = match?.nutrition_per_100g ?? null;
  if (lookup.status === "matched" && match && per100g) {
    return mapIngredient(result, dishIndex, targetIndex, (ingredient) => ({
      ...ingredient,
      match_status: "matched",
      matched_fdc_id: match.fdc_id,
      matched_description: match.description,
      nutrition_source: usdaSource(match),
      nutrition_per_100g: per100g,
      nutrition: scale(per100g, ingredient.estimated_weight_g),
      manual_nutrition: false,
    }));
  }

  return mapIngredient(result, dishIndex, targetIndex, (ingredient) => ({
    ...ingredient,
    match_status: "unmatched",
    matched_fdc_id: null,
    matched_description: null,
    nutrition_source: null,
    nutrition_per_100g: null,
    nutrition: null,
    manual_nutrition: false,
  }));
}

/** Store nutrition entered by the user (per 100 g) for an unmatched ingredient. */
export function setManualNutrition(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
  nutritionPer100g: NutritionValues,
): AnalysisResult {
  return mapIngredient(result, dishIndex, ingredientIndex, (ingredient) => ({
    ...ingredient,
    match_status: "unmatched",
    matched_fdc_id: null,
    matched_description: null,
    nutrition_source: MANUAL_SOURCE,
    nutrition_per_100g: nutritionPer100g,
    nutrition: scale(nutritionPer100g, ingredient.estimated_weight_g),
    manual_nutrition: true,
  }));
}

/** Remove manually (or otherwise) entered nutrition, returning the ingredient to unmatched. */
export function clearNutrition(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
): AnalysisResult {
  return mapIngredient(result, dishIndex, ingredientIndex, (ingredient) => ({
    ...ingredient,
    match_status: "unmatched",
    matched_fdc_id: null,
    matched_description: null,
    nutrition_source: null,
    nutrition_per_100g: null,
    nutrition: null,
    manual_nutrition: false,
  }));
}

/** Assign stable ids to any ingredients missing one (e.g. results saved by earlier builds). */
export function ensureIngredientIds(result: AnalysisResult): AnalysisResult {
  let changed = false;
  const dishes = result.dishes.map((dish) => ({
    ...dish,
    ingredients: dish.ingredients.map((ingredient) => {
      if (ingredient.id) return ingredient;
      changed = true;
      return { ...ingredient, id: newIngredientId() };
    }),
  }));
  return changed ? { ...result, dishes } : result;
}
