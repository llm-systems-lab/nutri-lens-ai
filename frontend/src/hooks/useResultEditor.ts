import { useCallback, useEffect, useRef, useState } from "react";

import type { AnalysisResult } from "../api";
import { updateHistoryEntry } from "../lib/history";
import { removeIngredient, setIngredientWeight, zeroNutrition } from "../lib/recalculate";
import { clearEditedResult, loadEditedResult, saveEditedResult } from "../lib/session";

const EMPTY_RESULT: AnalysisResult = {
  filename: "",
  content_type: "",
  dishes: [],
  nutrition: zeroNutrition(),
  is_partial: false,
  missing_ingredients: [],
};

/**
 * Owns the editable copy of an analysis.
 *
 * The original result is immutable; edits are applied to a draft that is persisted under a
 * separate sessionStorage key, so a refresh keeps edits while Reset restores the original. When
 * the analysis belongs to a history entry (`historyId`), edits are also written back to IndexedDB.
 */
export function useResultEditor(original: AnalysisResult | null, historyId: string | null = null) {
  const source = original ?? EMPTY_RESULT;
  const [result, setResult] = useState<AnalysisResult>(() => loadEditedResult() ?? source);
  const [isEdited, setIsEdited] = useState<boolean>(() => loadEditedResult() !== null);
  const resultRef = useRef(result);

  useEffect(() => {
    resultRef.current = result;
  }, [result]);

  const persist = useCallback(
    (next: AnalysisResult) => {
      saveEditedResult(next);
      if (historyId) {
        void updateHistoryEntry(historyId, { current: next, updatedAt: Date.now() });
      }
    },
    [historyId],
  );

  const commit = useCallback(
    (next: AnalysisResult) => {
      resultRef.current = next;
      setResult(next);
      setIsEdited(true);
      persist(next);
    },
    [persist],
  );

  const setWeight = useCallback(
    (dishIndex: number, ingredientIndex: number, weightG: number) => {
      commit(setIngredientWeight(resultRef.current, dishIndex, ingredientIndex, weightG));
    },
    [commit],
  );

  const removeAt = useCallback(
    (dishIndex: number, ingredientIndex: number) => {
      commit(removeIngredient(resultRef.current, dishIndex, ingredientIndex));
    },
    [commit],
  );

  const reset = useCallback(() => {
    clearEditedResult();
    resultRef.current = source;
    setResult(source);
    setIsEdited(false);
    if (historyId) {
      void updateHistoryEntry(historyId, { current: source, updatedAt: Date.now() });
    }
  }, [source, historyId]);

  return { result, isEdited, setWeight, removeAt, reset };
}
