const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const ALLOWED_TYPES: string[] = ["image/jpeg", "image/png", "image/webp"];
export const MAX_FILE_SIZE = 10 * 1024 * 1024;

export type NutritionValues = {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
};

export type AnalyzedIngredient = {
  name: string;
  estimated_weight_g: number;
  confidence: number;
  matched_fdc_id: number | null;
  matched_description: string | null;
  nutrition_per_100g: NutritionValues | null;
  nutrition: NutritionValues | null;
};

export type AnalyzedDish = {
  name: string;
  ingredients: AnalyzedIngredient[];
  nutrition: NutritionValues;
};

export type AnalysisResult = {
  filename: string;
  content_type: string;
  dishes: AnalyzedDish[];
  nutrition: NutritionValues;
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
