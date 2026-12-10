import type {
  AnalysisResult,
  AnalyzedDish,
  AnalyzedIngredient,
  NutritionValues,
} from "../api";

/** Practical bounds for an ingredient weight in grams. */
export const MIN_WEIGHT_G = 1;
export const MAX_WEIGHT_G = 5000;

/** A weight is valid when it is a finite number greater than 0 and within the limit. */
export function isValidWeight(value: number): boolean {
  return Number.isFinite(value) && value > 0 && value <= MAX_WEIGHT_G;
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

/**
 * Recompute one ingredient's nutrition from its (unmodified) `nutrition_per_100g` and weight.
 * Ingredients without USDA nutrition keep `nutrition: null` — values are never invented or
 * silently treated as zero.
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
      missing.push(ingredient.name);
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
    total = add(total, dish.nutrition);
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

/** Set an ingredient's weight and recalculate all dependent nutrition. */
export function setIngredientWeight(
  result: AnalysisResult,
  dishIndex: number,
  ingredientIndex: number,
  weightG: number,
): AnalysisResult {
  const dishes = result.dishes.map((dish, dIndex) => {
    if (dIndex !== dishIndex) return dish;
    const ingredients = dish.ingredients.map((ingredient, iIndex) =>
      iIndex === ingredientIndex ? { ...ingredient, estimated_weight_g: weightG } : ingredient,
    );
    return { ...dish, ingredients };
  });
  return recalcResult({ ...result, dishes });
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
