import { useState } from "react";
import {
  Box,
  Button,
  Flex,
  HStack,
  IconButton,
  Input,
  Select,
  Spinner,
  Tag,
  Text,
  Tooltip,
  VStack,
} from "@chakra-ui/react";

import type { AnalyzedIngredient, FoodState, NutritionValues } from "../../api";
import {
  DEFAULT_FOOD_STATE,
  FOOD_STATE_LABEL,
  FOOD_STATE_OPTIONS,
  ingredientStatus,
} from "../../lib/ingredient";
import {
  formatGrams,
  identificationConfidence,
  portionConfidence,
  round,
} from "../../lib/format";
import { MAX_WEIGHT_G, isValidNutrition, isValidWeight } from "../../lib/recalculate";
import { CheckIcon, CloseIcon, PencilIcon, PlusIcon, TrashIcon, UndoIcon } from "../icons";
import { ConfidenceMeter } from "./ConfidenceMeter";
import { IngredientStatusTag } from "./IngredientStatusTag";

const NUTRITION_TOOLTIP: Record<string, string> = {
  ambiguous: "An earlier version of NutriLens marked this match as ambiguous.",
  unmatched: "No suitable USDA match was found. Enter nutrition manually if you know it.",
};

const MANUAL_FIELDS: { key: keyof NutritionValues; label: string }[] = [
  { key: "calories", label: "kcal" },
  { key: "protein_g", label: "Protein" },
  { key: "carbs_g", label: "Carbs" },
  { key: "fat_g", label: "Fat" },
];

function nutritionToDrafts(nutrition: NutritionValues | null): Record<string, string> {
  return {
    calories: nutrition ? String(round(nutrition.calories, 1)) : "",
    protein_g: nutrition ? String(round(nutrition.protein_g, 1)) : "",
    carbs_g: nutrition ? String(round(nutrition.carbs_g, 1)) : "",
    fat_g: nutrition ? String(round(nutrition.fat_g, 1)) : "",
  };
}

type IngredientRowProps = {
  ingredient: AnalyzedIngredient;
  lookupLoading: boolean;
  onSave: (name: string, weightG: number, foodState: FoodState) => void;
  onRemove: () => void;
  onRetryLookup: () => void;
  onSetManualNutrition: (values: NutritionValues) => void;
  onClearNutrition: () => void;
};

export function IngredientRow({
  ingredient,
  lookupLoading,
  onSave,
  onRemove,
  onRetryLookup,
  onSetManualNutrition,
  onClearNutrition,
}: IngredientRowProps) {
  const status = ingredientStatus(ingredient);
  const state = ingredient.food_state ?? DEFAULT_FOOD_STATE;
  const hasNutrition = ingredient.nutrition != null;
  const isManual = ingredient.manual_nutrition === true;
  // An agent estimate is nutrition that is neither manual nor a USDA match; derive it without
  // comparing the human-readable source string so the two sides cannot drift.
  const isAiEstimate =
    hasNutrition &&
    !isManual &&
    ingredient.matched_fdc_id == null &&
    ingredient.match_status == null;
  const idConfidence = identificationConfidence(ingredient);
  const portion = portionConfidence(ingredient);
  const named = ingredient.name.trim().length > 0;

  // A brand-new ingredient (no name yet) opens straight into the name/weight editor.
  const [mode, setMode] = useState<"view" | "edit" | "manual">(
    ingredient.name ? "view" : "edit",
  );
  const [draftName, setDraftName] = useState(ingredient.name);
  const [draftWeight, setDraftWeight] = useState(
    String(round(ingredient.estimated_weight_g, 1)),
  );
  const [draftState, setDraftState] = useState<FoodState>(state);
  const [nutritionDraft, setNutritionDraft] = useState<Record<string, string>>(() =>
    nutritionToDrafts(ingredient.nutrition_per_100g ?? null),
  );
  const [error, setError] = useState<string | null>(null);

  const startEdit = () => {
    setDraftName(ingredient.name);
    setDraftWeight(String(round(ingredient.estimated_weight_g, 1)));
    setDraftState(state);
    setError(null);
    setMode("edit");
  };

  const startManual = () => {
    setNutritionDraft(nutritionToDrafts(ingredient.nutrition_per_100g ?? null));
    setError(null);
    setMode("manual");
  };

  const cancel = () => {
    setMode("view");
    setError(null);
  };

  const saveEdit = () => {
    const name = draftName.trim();
    if (!name) {
      setError("Enter an ingredient name.");
      return;
    }
    const parsed = Number(draftWeight);
    if (!isValidWeight(parsed)) {
      setError(`Enter a weight greater than 0 and up to ${MAX_WEIGHT_G} g.`);
      return;
    }
    onSave(name, round(parsed, 1), draftState);
    setMode("view");
    setError(null);
  };

  const saveManual = () => {
    const raw = [
      nutritionDraft.calories,
      nutritionDraft.protein_g,
      nutritionDraft.carbs_g,
      nutritionDraft.fat_g,
    ];
    // A blank field must not be silently stored as 0; require all four values.
    if (raw.some((value) => value == null || String(value).trim() === "")) {
      setError("Enter all four nutrition values (0 or greater).");
      return;
    }
    const rounded: NutritionValues = {
      calories: round(Number(nutritionDraft.calories), 2),
      protein_g: round(Number(nutritionDraft.protein_g), 2),
      carbs_g: round(Number(nutritionDraft.carbs_g), 2),
      fat_g: round(Number(nutritionDraft.fat_g), 2),
    };
    const allValid = (Object.keys(rounded) as (keyof NutritionValues)[]).every((key) =>
      isValidNutrition(rounded[key]),
    );
    if (!allValid) {
      setError("Enter nutrition values that are 0 or greater.");
      return;
    }
    onSetManualNutrition(rounded);
    setMode("view");
    setError(null);
  };

  return (
    <Flex
      role="group"
      py={4}
      gap={4}
      justify="space-between"
      align="flex-start"
      borderTopWidth="1px"
      borderColor={error ? "red.400" : "app.border"}
      _first={{ borderTopWidth: 0 }}
    >
      <VStack align="start" spacing={2} minW={0} flex={1}>
        {mode === "edit" ? (
          <HStack spacing={2} flexWrap="wrap" w="full">
            <Input
              size="sm"
              w={{ base: "full", sm: "180px" }}
              value={draftName}
              autoFocus
              placeholder="Ingredient name"
              borderColor={error ? "red.400" : "app.border"}
              onChange={(event) => {
                setDraftName(event.target.value);
                if (error) setError(null);
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  saveEdit();
                } else if (event.key === "Escape") {
                  cancel();
                }
              }}
              aria-label={`Name for ${ingredient.name || "new ingredient"}`}
            />
            <HStack spacing={2}>
              <Input
                type="number"
                size="sm"
                w="104px"
                inputMode="decimal"
                min={0}
                max={MAX_WEIGHT_G}
                step={1}
                value={draftWeight}
                borderColor={error ? "red.400" : "app.border"}
                onChange={(event) => {
                  setDraftWeight(event.target.value);
                  if (error) setError(null);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    saveEdit();
                  } else if (event.key === "Escape") {
                    cancel();
                  }
                }}
                aria-label={`Weight in grams for ${draftName || "new ingredient"}`}
              />
              <Text fontSize="xs" color="app.muted" fontWeight={600}>
                g
              </Text>
            </HStack>
            <Select
              size="sm"
              w="128px"
              value={draftState}
              borderColor={error ? "red.400" : "app.border"}
              onChange={(event) => setDraftState(event.target.value as FoodState)}
              aria-label={`Preparation state for ${draftName || "new ingredient"}`}
            >
              {FOOD_STATE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            <IconButton
              aria-label="Save ingredient"
              icon={<CheckIcon boxSize={4} />}
              size="xs"
              variant="solid"
              onClick={saveEdit}
            />
            <IconButton
              aria-label="Cancel edit"
              icon={<CloseIcon boxSize={4} />}
              size="xs"
              variant="ghost"
              onClick={cancel}
            />
          </HStack>
        ) : (
          <HStack spacing={2} flexWrap="wrap">
            <Text fontWeight={650} letterSpacing="-0.01em">
              {named ? ingredient.name : "Unnamed ingredient"}
            </Text>
            {named && (
              <Tag
                size="sm"
                bg="brand.soft"
                color="brand.softText"
                fontWeight={600}
                textTransform="capitalize"
              >
                {FOOD_STATE_LABEL[state]}
              </Tag>
            )}
            {named && (
              <Text fontSize="xs" color="app.muted" fontWeight={600}>
                {formatGrams(ingredient.estimated_weight_g)}
              </Text>
            )}
            {isManual && (
              <Tag size="sm" bg="lime.soft" color="lime.softText" fontWeight={700}>
                MANUAL
              </Tag>
            )}
            {isAiEstimate && (
              <Tag size="sm" bg="surfaceSunken" color="app.muted" fontWeight={700}>
                AI ESTIMATE
              </Tag>
            )}
          </HStack>
        )}

        {mode === "manual" && (
          <VStack align="start" spacing={2} w="full">
            <Text fontSize="2xs" color="app.muted" fontWeight={700} letterSpacing="0.04em">
              NUTRITION PER 100 G
            </Text>
            <HStack spacing={2} flexWrap="wrap" align="flex-end">
              {MANUAL_FIELDS.map((field) => (
                <VStack key={field.key} align="start" spacing={0.5}>
                  <Text fontSize="2xs" color="app.subtle" fontWeight={600}>
                    {field.label}
                  </Text>
                  <Input
                    type="number"
                    size="sm"
                    w="84px"
                    inputMode="decimal"
                    min={0}
                    step={0.1}
                    value={nutritionDraft[field.key] ?? ""}
                    borderColor={error ? "red.400" : "app.border"}
                    onChange={(event) => {
                      setNutritionDraft((prev) => ({ ...prev, [field.key]: event.target.value }));
                      if (error) setError(null);
                    }}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") {
                        event.preventDefault();
                        saveManual();
                      } else if (event.key === "Escape") {
                        cancel();
                      }
                    }}
                    aria-label={field.label}
                  />
                </VStack>
              ))}
              <HStack spacing={2}>
                <IconButton
                  aria-label="Save nutrition"
                  icon={<CheckIcon boxSize={4} />}
                  size="sm"
                  variant="solid"
                  onClick={saveManual}
                />
                <IconButton
                  aria-label="Cancel nutrition entry"
                  icon={<CloseIcon boxSize={4} />}
                  size="sm"
                  variant="ghost"
                  onClick={cancel}
                />
              </HStack>
            </HStack>
          </VStack>
        )}

        {mode !== "edit" && (ingredient.matched_description || ingredient.matched_fdc_id != null) && (
          <HStack spacing={2} maxW="full" color="app.muted">
            <Box as={CheckIcon} boxSize={3.5} color="brand.solid" flexShrink={0} />
            <Text fontSize="xs" noOfLines={1} title={ingredient.matched_description ?? undefined}>
              {ingredient.matched_description ?? "Unnamed USDA entry"}
            </Text>
            {ingredient.matched_fdc_id != null && (
              <Text fontSize="2xs" color="app.subtle" flexShrink={0}>
                #{ingredient.matched_fdc_id}
              </Text>
            )}
          </HStack>
        )}

        {mode === "view" && (idConfidence != null || portion != null) && (
          <HStack spacing={3} flexWrap="wrap">
            {idConfidence != null && (
              <ConfidenceMeter label="ID" value={idConfidence} color="brand.solid" />
            )}
            {portion != null && (
              <ConfidenceMeter label="Portion" value={portion} color="brand.deep" />
            )}
          </HStack>
        )}

        {error && (
          <Text fontSize="xs" color="red.400" fontWeight={600}>
            {error}
          </Text>
        )}
      </VStack>

      <VStack align="flex-end" spacing={2} flexShrink={0}>
        {lookupLoading ? (
          <HStack spacing={2} color="app.muted">
            <Spinner size="xs" color="brand.solid" />
            <Text fontSize="2xs" fontWeight={600}>
              Matching…
            </Text>
          </HStack>
        ) : hasNutrition && ingredient.nutrition ? (
          <>
            <Text
              fontSize="lg"
              fontWeight={750}
              letterSpacing="-0.02em"
              title={ingredient.nutrition_source ?? undefined}
            >
              {Math.round(ingredient.nutrition.calories)}
              <Text as="span" fontSize="2xs" color="app.muted" fontWeight={600} ml={1}>
                kcal
              </Text>
            </Text>
            <HStack spacing={2} fontSize="2xs" color="app.muted" fontWeight={600}>
              <Text>P {Math.round(ingredient.nutrition.protein_g)}</Text>
              <Text>C {Math.round(ingredient.nutrition.carbs_g)}</Text>
              <Text>F {Math.round(ingredient.nutrition.fat_g)}</Text>
            </HStack>
          </>
        ) : mode === "view" ? (
          <Tooltip label={NUTRITION_TOOLTIP[status] ?? ""} hasArrow>
            <Box>
              <IngredientStatusTag status={status} />
            </Box>
          </Tooltip>
        ) : null}

        {mode === "view" && (
          <HStack spacing={1} flexWrap="wrap" justify="flex-end">
            {!lookupLoading && !hasNutrition && named && !isManual && (
              <Button
                size="xs"
                variant="outline"
                leftIcon={<PlusIcon boxSize={3.5} />}
                onClick={startManual}
              >
                Enter nutrition
              </Button>
            )}
            {!lookupLoading && !hasNutrition && named && !isManual && (
              <Tooltip label="Retry USDA lookup" hasArrow>
                <IconButton
                  aria-label={`Retry USDA lookup for ${ingredient.name}`}
                  icon={<UndoIcon boxSize={4} />}
                  size="xs"
                  variant="ghost"
                  color="app.muted"
                  _hover={{ color: "brand.softText", bg: "brand.soft" }}
                  onClick={onRetryLookup}
                />
              </Tooltip>
            )}
            {isManual && (
              <Button size="xs" variant="ghost" onClick={startManual}>
                Edit nutrition
              </Button>
            )}
            {isManual && (
              <Tooltip label="Clear nutrition" hasArrow>
                <IconButton
                  aria-label={`Clear nutrition for ${ingredient.name}`}
                  icon={<CloseIcon boxSize={4} />}
                  size="xs"
                  variant="ghost"
                  color="app.muted"
                  _hover={{ color: "red.400", bg: "surfaceSunken" }}
                  onClick={onClearNutrition}
                />
              </Tooltip>
            )}
            <Tooltip label="Edit name / weight" hasArrow>
              <IconButton
                aria-label={`Edit ${ingredient.name || "ingredient"}`}
                icon={<PencilIcon boxSize={4} />}
                size="xs"
                variant="ghost"
                color="app.muted"
                _hover={{ color: "brand.softText", bg: "brand.soft" }}
                onClick={startEdit}
              />
            </Tooltip>
            <Tooltip label="Remove ingredient" hasArrow>
              <IconButton
                aria-label={`Remove ${ingredient.name || "ingredient"}`}
                icon={<TrashIcon boxSize={4} />}
                size="xs"
                variant="ghost"
                color="app.muted"
                _hover={{ color: "red.400", bg: "surfaceSunken" }}
                onClick={onRemove}
              />
            </Tooltip>
          </HStack>
        )}
      </VStack>
    </Flex>
  );
}
