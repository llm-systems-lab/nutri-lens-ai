import type { NutritionValues } from "../api";

export type MacroKey = "protein" | "carbs" | "fat";

/** Calorie contributions from macros (protein/carbs 4 kcal/g, fat 9 kcal/g). */
export function macroCalories(nutrition: NutritionValues): {
  protein: number;
  carbs: number;
  fat: number;
  total: number;
} {
  const protein = nutrition.protein_g * 4;
  const carbs = nutrition.carbs_g * 4;
  const fat = nutrition.fat_g * 9;
  return { protein, carbs, fat, total: protein + carbs + fat };
}

const MACRO_LABEL: Record<MacroKey, string> = {
  protein: "Protein",
  carbs: "Carbs",
  fat: "Fat",
};

const MACRO_COLOR: Record<MacroKey, string> = {
  protein: "protein.500",
  carbs: "carbs.500",
  fat: "fat.500",
};

export type MacroRow = {
  key: MacroKey;
  label: string;
  grams: number;
  value: number;
  color: string;
};

export function macroRows(nutrition: NutritionValues): MacroRow[] {
  const { protein, carbs, fat } = macroCalories(nutrition);
  return [
    { key: "protein", label: MACRO_LABEL.protein, grams: nutrition.protein_g, value: protein, color: MACRO_COLOR.protein },
    { key: "carbs", label: MACRO_LABEL.carbs, grams: nutrition.carbs_g, value: carbs, color: MACRO_COLOR.carbs },
    { key: "fat", label: MACRO_LABEL.fat, grams: nutrition.fat_g, value: fat, color: MACRO_COLOR.fat },
  ];
}
