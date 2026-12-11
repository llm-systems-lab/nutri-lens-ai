const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const ALLOWED_TYPES: string[] = ["image/jpeg", "image/png", "image/webp"];
export const MAX_FILE_SIZE = 10 * 1024 * 1024;

export type FoodState = "raw" | "cooked" | "dried" | "canned" | "unknown";
/** `ambiguous` is only ever produced by older saved results; new lookups return matched/unmatched. */
export type MatchStatus = "matched" | "unmatched" | "ambiguous";

export type NutritionValues = {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
};

export type AnalyzedIngredient = {
  /** Stable client-side identity for editing and async USDA lookups. */
  id?: string;
  name: string;
  food_state?: FoodState;
  estimated_weight_g: number;
  identification_confidence?: number;
  portion_confidence?: number;
  /** Deprecated alias of identification_confidence, kept for compatibility. */
  confidence?: number;
  match_status?: MatchStatus;
  matched_fdc_id?: number | null;
  matched_description?: string | null;
  nutrition_source?: string | null;
  nutrition_per_100g?: NutritionValues | null;
  nutrition?: NutritionValues | null;
  /** True when the user entered nutrition by hand instead of a USDA match. */
  manual_nutrition?: boolean;
};

export type AnalyzedDish = {
  name: string;
  ingredients: AnalyzedIngredient[];
  /** Computed in the browser from the confirmed weights and nutrition. */
  nutrition?: NutritionValues;
  is_partial?: boolean;
  missing_ingredients?: string[];
};

export type AnalysisResult = {
  filename: string;
  content_type: string;
  dishes: AnalyzedDish[];
  nutrition?: NutritionValues;
  is_partial?: boolean;
  missing_ingredients?: string[];
};

export type USDAFoodMatch = {
  fdc_id: number;
  description: string;
  data_type: string | null;
  nutrition_per_100g: NutritionValues | null;
};

export type IngredientLookupResult = {
  status: MatchStatus;
  match: USDAFoodMatch | null;
};

/** Why an analysis request failed: a rejection (`422`) vs. a transient/service failure. */
export type AnalysisErrorKind = "rejected" | "failed";

export class AnalysisRequestError extends Error {
  readonly kind: AnalysisErrorKind;

  constructor(message: string, kind: AnalysisErrorKind) {
    super(message);
    this.name = "AnalysisRequestError";
    this.kind = kind;
  }
}

export async function analyzeImage(file: File): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append("file", file);

  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/v1/analyze`, {
      method: "POST",
      body: formData,
    });
  } catch {
    throw new AnalysisRequestError(
      "We couldn't reach the analysis service. Check your connection and try again.",
      "failed",
    );
  }

  if (!response.ok) {
    const detail = await response
      .json()
      .then((body: { detail?: string }) => body.detail)
      .catch(() => undefined);
    // 422 means the image was rejected (e.g. no identifiable food); retrying it is pointless.
    const kind: AnalysisErrorKind = response.status === 422 ? "rejected" : "failed";
    throw new AnalysisRequestError(detail ?? `Request failed (${response.status})`, kind);
  }

  return (await response.json()) as AnalysisResult;
}

/**
 * Look up a single ingredient in USDA FoodData Central.
 *
 * Called whenever an ingredient is added or its name changes. Returns the selected food with its
 * nutrition per 100 g, or `unmatched` when nothing suitable is found (manual entry).
 */
export async function lookupIngredient(
  name: string,
  foodState: FoodState = "unknown",
): Promise<IngredientLookupResult> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/v1/usda/lookup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, food_state: foodState }),
    });
  } catch {
    throw new Error("We couldn't reach the USDA lookup service.");
  }

  if (!response.ok) {
    const detail = await response
      .json()
      .then((body: { detail?: string }) => body.detail)
      .catch(() => undefined);
    throw new Error(detail ?? `USDA lookup failed (${response.status})`);
  }

  return (await response.json()) as IngredientLookupResult;
}
