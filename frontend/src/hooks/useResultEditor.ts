import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  lookupIngredient,
  type AnalysisResult,
  type FoodState,
  type IngredientLookupResult,
  type NutritionValues,
} from "../api";
import { updateHistoryEntry } from "../lib/history";
import {
  addIngredient,
  applyLookup,
  clearNutrition,
  ensureIngredientIds,
  renameIngredient,
  removeIngredient,
  setIngredientWeight,
  setManualNutrition,
  zeroNutrition,
} from "../lib/recalculate";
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
 *
 * Renaming an ingredient or adding one triggers a USDA lookup through the backend; the lookup is
 * folded into the draft (and history) when it resolves, guarded against renames that happen while
 * it is in flight.
 */
export function useResultEditor(original: AnalysisResult | null, historyId: string | null = null) {
  const source = useMemo(() => ensureIngredientIds(original ?? EMPTY_RESULT), [original]);
  const [result, setResult] = useState<AnalysisResult>(() =>
    ensureIngredientIds(loadEditedResult() ?? source),
  );
  const [isEdited, setIsEdited] = useState<boolean>(() => loadEditedResult() !== null);
  const [pending, setPending] = useState<Record<string, boolean>>({});
  const resultRef = useRef(result);
  // Bumped on Reset so lookups that resolve afterwards are discarded instead of re-applying.
  const generationRef = useRef(0);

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

  const runLookup = useCallback(
    async (
      dishIndex: number,
      ingredientIndex: number,
      name: string,
      foodState: FoodState,
      ingredientId?: string,
    ) => {
      const key = `${dishIndex}:${ingredientIndex}`;
      const generation = generationRef.current;
      setPending((prev) => ({ ...prev, [key]: true }));
      let lookup: IngredientLookupResult;
      try {
        lookup = await lookupIngredient(name, foodState);
      } catch {
        lookup = { status: "unmatched", match: null };
      }
      // Ignore a response that arrives after a Reset, so it cannot undo the reset.
      if (generation === generationRef.current) {
        commit(
          applyLookup(resultRef.current, dishIndex, ingredientIndex, name, lookup, ingredientId),
        );
      }
      setPending((prev) => {
        const next = { ...prev };
        delete next[key];
        return next;
      });
    },
    [commit],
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

  const addAt = useCallback(
    (dishIndex: number) => {
      commit(addIngredient(resultRef.current, dishIndex));
    },
    [commit],
  );

  const renameAt = useCallback(
    (dishIndex: number, ingredientIndex: number, name: string) => {
      const ingredient = resultRef.current.dishes[dishIndex]?.ingredients[ingredientIndex];
      commit(renameIngredient(resultRef.current, dishIndex, ingredientIndex, name));
      if (ingredient && name.trim()) {
        void runLookup(dishIndex, ingredientIndex, name, ingredient.food_state ?? "unknown", ingredient.id);
      }
    },
    [commit, runLookup],
  );

  const relookupAt = useCallback(
    (dishIndex: number, ingredientIndex: number) => {
      const ingredient = resultRef.current.dishes[dishIndex]?.ingredients[ingredientIndex];
      if (ingredient?.name.trim()) {
        void runLookup(
          dishIndex,
          ingredientIndex,
          ingredient.name,
          ingredient.food_state ?? "unknown",
          ingredient.id,
        );
      }
    },
    [runLookup],
  );

  const setManual = useCallback(
    (
      dishIndex: number,
      ingredientIndex: number,
      values: NutritionValues,
    ) => {
      commit(setManualNutrition(resultRef.current, dishIndex, ingredientIndex, values));
    },
    [commit],
  );

  const clearNutritionAt = useCallback(
    (dishIndex: number, ingredientIndex: number) => {
      commit(clearNutrition(resultRef.current, dishIndex, ingredientIndex));
    },
    [commit],
  );

  const reset = useCallback(() => {
    generationRef.current += 1;
    clearEditedResult();
    resultRef.current = source;
    setResult(source);
    setIsEdited(false);
    setPending({});
    if (historyId) {
      void updateHistoryEntry(historyId, { current: source, updatedAt: Date.now() });
    }
  }, [source, historyId]);

  return {
    result,
    isEdited,
    pending,
    setWeight,
    removeAt,
    addAt,
    renameAt,
    relookupAt,
    setManual,
    clearNutritionAt,
    reset,
  };
}
