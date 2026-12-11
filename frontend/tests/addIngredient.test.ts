/**
 * Regression tests for the add-ingredient flow, focused on the "add apple to Croissants" case.
 *
 * Runs with Node's built-in test runner (no extra dependencies) against the pure client-side
 * logic that the results UI uses: adding an ingredient, saving its name/state, applying a USDA
 * lookup result, and rescaling weights.
 *
 *   yarn test        # node --test tests/*.test.ts
 */

import { test } from "node:test";
import assert from "node:assert/strict";

import {
  addIngredient,
  applyLookup,
  DEFAULT_WEIGHT_G,
  setIngredientWeight,
  updateIngredientDetails,
} from "../src/lib/recalculate.ts";
import {
  DEFAULT_FOOD_STATE,
  FOOD_STATE_LABEL,
  FOOD_STATE_OPTIONS,
} from "../src/lib/ingredient.ts";

const CROISSANT_NUTRITION = { calories: 406, protein_g: 8.2, carbs_g: 45.8, fat_g: 21 };
const APPLE_MATCH = {
  status: "matched" as const,
  match: {
    fdc_id: 1750340,
    description: "Apple, raw",
    data_type: "Foundation",
    nutrition_per_100g: { calories: 52, protein_g: 0.26, carbs_g: 13.8, fat_g: 0.17 },
  },
};

function croissantsResult() {
  return {
    filename: "croissants.jpg",
    content_type: "image/jpeg",
    dishes: [
      {
        name: "Croissants",
        ingredients: [
          {
            id: "c1",
            name: "Croissants",
            food_state: "cooked" as const,
            estimated_weight_g: 60,
            identification_confidence: 0.9,
            portion_confidence: 0.5,
            match_status: "matched" as const,
            matched_fdc_id: 123,
            matched_description: "Croissant, butter",
            nutrition_source: "USDA FoodData Central (SR Legacy)",
            nutrition_per_100g: CROISSANT_NUTRITION,
            nutrition: { calories: 243.6, protein_g: 4.92, carbs_g: 27.48, fat_g: 12.6 },
          },
        ],
      },
    ],
    nutrition: { calories: 243.6, protein_g: 4.92, carbs_g: 27.48, fat_g: 12.6 },
    is_partial: false,
    missing_ingredients: [] as string[],
  };
}

/** Add an ingredient, name it "apple", and return the result and the new ingredient id. */
function addApple() {
  const added = addIngredient(croissantsResult(), 0);
  const id = added.dishes[0].ingredients[1].id as string;
  const saved = updateIngredientDetails(added, 0, 1, "apple", "raw");
  return { saved, id };
}

test("adding an ingredient appends to the dish and keeps the parent dish name", () => {
  const added = addIngredient(croissantsResult(), 0);

  assert.equal(added.dishes.length, 1);
  assert.equal(added.dishes[0].name, "Croissants");
  assert.equal(added.dishes[0].ingredients.length, 2);

  const apple = added.dishes[0].ingredients[1];
  assert.equal(apple.name, "");
  assert.equal(apple.food_state, DEFAULT_FOOD_STATE);
  assert.equal(apple.estimated_weight_g, DEFAULT_WEIGHT_G);
  assert.ok(apple.id && apple.id.length > 0);
});

test("new ingredients never show a broken state label and offer a selector", () => {
  assert.notEqual(FOOD_STATE_LABEL.unknown, "State?");
  assert.ok(FOOD_STATE_OPTIONS.length >= 5);
  assert.ok(FOOD_STATE_OPTIONS.some((option) => option.value === DEFAULT_FOOD_STATE));
  for (const state of ["raw", "cooked", "dried", "canned"]) {
    assert.ok(FOOD_STATE_OPTIONS.some((option) => option.value === state));
  }
});

test("naming the new ingredient preserves the entered name and the dish name", () => {
  const { saved } = addApple();

  assert.equal(saved.dishes[0].name, "Croissants");
  assert.equal(saved.dishes[0].ingredients[1].name, "apple");
  assert.equal(saved.dishes[0].ingredients[1].food_state, "raw");
});

test("a successful lookup attaches the match and nutrition per 100 g", () => {
  const { saved, id } = addApple();

  const withMatch = applyLookup(saved, 0, 1, "apple", APPLE_MATCH, id);
  const apple = withMatch.dishes[0].ingredients[1];

  assert.equal(withMatch.dishes[0].name, "Croissants");
  assert.equal(apple.name, "apple");
  assert.equal(apple.match_status, "matched");
  assert.equal(apple.matched_description, "Apple, raw");
  assert.equal(apple.matched_fdc_id, 1750340);
  assert.deepEqual(apple.nutrition_per_100g, APPLE_MATCH.match.nutrition_per_100g);
  // 100 g default weight scales per-100 g values to themselves.
  assert.deepEqual(apple.nutrition, APPLE_MATCH.match.nutrition_per_100g);
});

test("a no-match lookup marks the ingredient and keeps the UI stable", () => {
  const { saved, id } = addApple();

  const unmatched = applyLookup(saved, 0, 1, "apple", { status: "unmatched", match: null }, id);
  const apple = unmatched.dishes[0].ingredients[1];

  assert.equal(unmatched.dishes[0].name, "Croissants");
  assert.equal(apple.name, "apple");
  assert.equal(apple.match_status, "unmatched");
  assert.equal(apple.matched_fdc_id, null);
  assert.equal(apple.nutrition_per_100g, null);
  assert.equal(apple.nutrition, null);
  assert.equal(unmatched.is_partial, true);
});

test("a lookup response for a different name is ignored (stale response)", () => {
  const { saved, id } = addApple();

  // The ingredient is no longer "apple" (e.g. renamed again while the lookup was in flight).
  const renamed = updateIngredientDetails(saved, 0, 1, "pear", "raw");
  const applied = applyLookup(renamed, 0, 1, "apple", APPLE_MATCH, id);

  assert.equal(applied.dishes[0].ingredients[1].name, "pear");
  assert.equal(applied.dishes[0].ingredients[1].match_status, undefined);
  assert.equal(applied.dishes[0].ingredients[1].nutrition, null);
});

test("weight changes rescale nutrition and totals without renaming the dish", () => {
  const { saved, id } = addApple();
  const withMatch = applyLookup(saved, 0, 1, "apple", APPLE_MATCH, id);

  const rescaled = setIngredientWeight(withMatch, 0, 1, 150);
  const apple = rescaled.dishes[0].ingredients[1];

  assert.equal(rescaled.dishes[0].name, "Croissants");
  assert.equal(apple.nutrition?.calories, 78);
  assert.equal(apple.nutrition?.carbs_g, 20.7);
  // Dish total = croissant (243.6) + apple at 150 g (78).
  assert.equal(rescaled.dishes[0].nutrition?.calories, 321.6);
});

test("changing the preparation state clears the previous match", () => {
  const { saved, id } = addApple();
  const withMatch = applyLookup(saved, 0, 1, "apple", APPLE_MATCH, id);

  const restated = updateIngredientDetails(withMatch, 0, 1, "apple", "cooked");
  const apple = restated.dishes[0].ingredients[1];

  assert.equal(restated.dishes[0].name, "Croissants");
  assert.equal(apple.food_state, "cooked");
  assert.equal(apple.match_status, undefined);
  assert.equal(apple.nutrition, null);
});
