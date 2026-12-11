import type { AnalyzedIngredient } from "../api";

export function round(value: number, digits = 0): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}

export function formatKcal(value: number): string {
  return `${Math.round(value)}`;
}

export function formatGrams(value: number): string {
  const rounded = round(value, 1);
  return Number.isInteger(rounded) ? `${rounded} g` : `${rounded.toFixed(1)} g`;
}

export function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function formatFileSize(bytes: number): string {
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function identificationConfidence(ingredient: AnalyzedIngredient): number | undefined {
  return ingredient.identification_confidence ?? ingredient.confidence;
}

export function portionConfidence(ingredient: AnalyzedIngredient): number | undefined {
  return ingredient.portion_confidence ?? ingredient.confidence;
}
