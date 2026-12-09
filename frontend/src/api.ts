const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const ALLOWED_TYPES: string[] = ["image/jpeg", "image/png", "image/webp"];
export const MAX_FILE_SIZE = 10 * 1024 * 1024;

export type DetectedFood = {
  name: string;
  confidence: number;
  calories: number;
};

export type AnalysisResult = {
  filename: string;
  content_type: string;
  foods: DetectedFood[];
  total_calories: number;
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
