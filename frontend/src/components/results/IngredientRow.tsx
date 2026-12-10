import { Box, Flex, HStack, Tag, Text, Tooltip, VStack } from "@chakra-ui/react";

import type { AnalyzedIngredient } from "../../api";
import { FOOD_STATE_LABEL, ingredientStatus } from "../../lib/ingredient";
import { identificationConfidence, formatGrams, portionConfidence } from "../../lib/format";
import { CheckIcon } from "../icons";
import { ConfidenceMeter } from "./ConfidenceMeter";
import { IngredientStatusTag } from "./IngredientStatusTag";

const NUTRITION_TOOLTIP: Record<string, string> = {
  ambiguous: "Several USDA candidates fit too closely to choose.",
  unmatched: "No USDA nutrition could be retrieved for this ingredient.",
};

export function IngredientRow({ ingredient }: { ingredient: AnalyzedIngredient }) {
  const status = ingredientStatus(ingredient);
  const state = ingredient.food_state ?? "unknown";
  const hasNutrition = ingredient.nutrition != null;

  return (
    <Flex
      py={4}
      gap={4}
      justify="space-between"
      align="flex-start"
      borderTopWidth="1px"
      borderColor="app.border"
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
          <Text fontSize="xs" color="app.muted" fontWeight={600}>
            {formatGrams(ingredient.estimated_weight_g)}
          </Text>
        </HStack>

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
