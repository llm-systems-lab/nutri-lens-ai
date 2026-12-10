import { useState } from "react";
import {
  Box,
  Flex,
  HStack,
  IconButton,
  Input,
  Tag,
  Text,
  Tooltip,
  VStack,
} from "@chakra-ui/react";

import type { AnalyzedIngredient } from "../../api";
import { FOOD_STATE_LABEL, ingredientStatus } from "../../lib/ingredient";
import {
  formatGrams,
  identificationConfidence,
  portionConfidence,
  round,
} from "../../lib/format";
import { MAX_WEIGHT_G, isValidWeight } from "../../lib/recalculate";
import { CheckIcon, CloseIcon, PencilIcon, TrashIcon } from "../icons";
import { ConfidenceMeter } from "./ConfidenceMeter";
import { IngredientStatusTag } from "./IngredientStatusTag";

const NUTRITION_TOOLTIP: Record<string, string> = {
  ambiguous: "Several USDA candidates fit too closely to choose.",
  unmatched: "No USDA nutrition could be retrieved for this ingredient.",
};

type IngredientRowProps = {
  ingredient: AnalyzedIngredient;
  onChangeWeight: (weightG: number) => void;
  onRemove: () => void;
};

export function IngredientRow({ ingredient, onChangeWeight, onRemove }: IngredientRowProps) {
  const status = ingredientStatus(ingredient);
  const state = ingredient.food_state ?? "unknown";
  const hasNutrition = ingredient.nutrition != null;

  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);

  const startEdit = () => {
    setDraft(String(round(ingredient.estimated_weight_g, 1)));
    setError(null);
    setEditing(true);
  };

  const cancel = () => {
    setEditing(false);
    setError(null);
  };

  const save = () => {
    const parsed = Number(draft);
    if (!isValidWeight(parsed)) {
      setError(`Enter a weight greater than 0 and up to ${MAX_WEIGHT_G} g.`);
      return;
    }
    onChangeWeight(round(parsed, 1));
    setEditing(false);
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
        <HStack spacing={2} flexWrap="wrap">
          <Text fontWeight={650} letterSpacing="-0.01em">
            {ingredient.name}
          </Text>
          <Tag size="sm" bg="brand.soft" color="brand.softText" fontWeight={600} textTransform="capitalize">
            {FOOD_STATE_LABEL[state]}
          </Tag>
          {!editing && (
            <Text fontSize="xs" color="app.muted" fontWeight={600}>
              {formatGrams(ingredient.estimated_weight_g)}
            </Text>
          )}
        </HStack>

        {editing && (
          <>
            <HStack spacing={2} flexWrap="wrap">
              <Input
                type="number"
                size="sm"
                w="112px"
                inputMode="decimal"
                min={0}
                max={MAX_WEIGHT_G}
                step={1}
                value={draft}
                autoFocus
                borderColor={error ? "red.400" : "app.border"}
                onChange={(event) => {
                  setDraft(event.target.value);
                  if (error) setError(null);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    save();
                  } else if (event.key === "Escape") {
                    cancel();
                  }
                }}
                aria-label={`Weight in grams for ${ingredient.name}`}
              />
              <Text fontSize="xs" color="app.muted" fontWeight={600}>
                g
              </Text>
              <IconButton
                aria-label="Save weight"
                icon={<CheckIcon boxSize={4} />}
                size="xs"
                variant="solid"
                onClick={save}
              />
              <IconButton
                aria-label="Cancel edit"
                icon={<CloseIcon boxSize={4} />}
                size="xs"
                variant="ghost"
                onClick={cancel}
              />
            </HStack>
            {error && (
              <Text fontSize="xs" color="red.400" fontWeight={600}>
                {error}
              </Text>
            )}
          </>
        )}

        {(ingredient.matched_description || ingredient.matched_fdc_id != null) && (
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

        <HStack spacing={3} flexWrap="wrap">
          <ConfidenceMeter label="ID" value={identificationConfidence(ingredient)} color="brand.solid" />
          <ConfidenceMeter label="Portion" value={portionConfidence(ingredient)} color="brand.deep" />
        </HStack>
      </VStack>

      <VStack align="flex-end" spacing={2} flexShrink={0}>
        {!editing && (
          <HStack
            spacing={1}
            opacity={{ base: 1, md: 0 }}
            transition="opacity 0.15s ease"
            _groupHover={{ opacity: 1 }}
            _focusWithin={{ opacity: 1 }}
          >
            <Tooltip label="Edit weight" hasArrow>
              <IconButton
                aria-label={`Edit weight for ${ingredient.name}`}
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
                aria-label={`Remove ${ingredient.name}`}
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

        {hasNutrition && ingredient.nutrition ? (
          <>
            <Text fontSize="lg" fontWeight={750} letterSpacing="-0.02em">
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
        ) : (
          <Tooltip label={NUTRITION_TOOLTIP[status] ?? ""} hasArrow>
            <Box>
              <IngredientStatusTag status={status} />
            </Box>
          </Tooltip>
        )}
      </VStack>
    </Flex>
  );
}
