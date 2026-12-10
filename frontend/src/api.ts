const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const ALLOWED_TYPES: string[] = ["image/jpeg", "image/png", "image/webp"];
export const MAX_FILE_SIZE = 10 * 1024 * 1024;

export type FoodState = "raw" | "cooked" | "dried" | "canned" | "unknown";
export type MatchStatus = "matched" | "unmatched" | "ambiguous";

export type NutritionValues = {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
};

export type AnalyzedIngredient = {
  name: string;
  food_state?: FoodState;
  estimated_weight_g: number;
  identification_confidence?: number;
  portion_confidence?: number;
  /** Deprecated alias of identification_confidence, kept for compatibility. */
  confidence: number;
  match_status?: MatchStatus;
  matched_fdc_id: number | null;
  matched_description: string | null;
  nutrition_source?: string | null;
  nutrition_per_100g: NutritionValues | null;
  nutrition: NutritionValues | null;
};

export type AnalyzedDish = {
  name: string;
  ingredients: AnalyzedIngredient[];
  nutrition: NutritionValues;
  is_partial?: boolean;
  missing_ingredients?: string[];
};

export type AnalysisResult = {
  filename: string;
  content_type: string;
  dishes: AnalyzedDish[];
  nutrition: NutritionValues;
  is_partial?: boolean;
  missing_ingredients?: string[];
};

export async function analyzeImage(file: File): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_URL}/api/v1/analyze`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const detail = await response
      .json()
      .then((body: { detail?: string }) => body.detail)
      .catch(() => undefined);
    throw new Error(detail ?? `Request failed (${response.status})`);
  }

  return (await response.json()) as AnalysisResult;
}
