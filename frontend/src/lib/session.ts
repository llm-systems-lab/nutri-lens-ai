import type { AnalysisResult } from "../api";

const RESULT_KEY = "nutrilens:analysis:result";
const IMAGE_KEY = "nutrilens:analysis:image";

/** Analysis payload persisted for the `/results` page across refreshes. */
export type StoredAnalysis = {
  result: AnalysisResult;
  /** Data URL of the original photo so the preview survives a refresh. */
  imagePreview: string | null;
};

function isAnalysisResult(value: unknown): value is AnalysisResult {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<AnalysisResult>;
  return typeof candidate.filename === "string" && Array.isArray(candidate.dishes);
}

/**
 * Persist the latest analysis to `sessionStorage`.
 *
 * The analysis JSON and the image preview are stored under separate keys so a large preview
 * (base64 of up to a 10 MB photo can exceed the ~5 MB sessionStorage quota) can never prevent
 * the analysis result itself from persisting. Both writes are best-effort and never throw.
 */
export function saveAnalysis(data: StoredAnalysis): void {
  try {
    sessionStorage.setItem(RESULT_KEY, JSON.stringify(data.result));
  } catch {
    /* storage unavailable or quota exceeded */
  }

  try {
    if (data.imagePreview) {
      sessionStorage.setItem(IMAGE_KEY, data.imagePreview);
    } else {
      sessionStorage.removeItem(IMAGE_KEY);
    }
  } catch {
    /* preview dropped, the analysis result is still preserved */
  }
}

/** Read the persisted analysis, ignoring anything that is missing or malformed. */
export function loadAnalysis(): StoredAnalysis | null {
  try {
    const raw = sessionStorage.getItem(RESULT_KEY);
    if (!raw) return null;
    const result = JSON.parse(raw) as unknown;
    if (!isAnalysisResult(result)) return null;

    let imagePreview: string | null = null;
    try {
      imagePreview = sessionStorage.getItem(IMAGE_KEY);
    } catch {
      imagePreview = null;
    }

    return { result, imagePreview };
  } catch {
    return null;
  }
}
