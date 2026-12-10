import { Box, Flex, Heading, HStack, Text, VStack } from "@chakra-ui/react";

import type { AnalyzedDish } from "../../api";
import { IngredientRow } from "./IngredientRow";
import { MacroStrip } from "./MacroStrip";
import { PartialBadge } from "./PartialBadge";

type DishCardProps = {
  dish: AnalyzedDish;
  dishIndex: number;
  onWeightChange: (dishIndex: number, ingredientIndex: number, weightG: number) => void;
  onRemoveIngredient: (dishIndex: number, ingredientIndex: number) => void;
};

export function DishCard({
  dish,
  dishIndex,
  onWeightChange,
  onRemoveIngredient,
}: DishCardProps) {
  const missing = dish.missing_ingredients ?? [];
  const partial = dish.is_partial ?? missing.length > 0;
  const ingredientCount = dish.ingredients.length;

  return (
    <Box
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
      p={{ base: 5, md: 6 }}
    >
      <Flex justify="space-between" align="flex-start" gap={4} mb={5}>
        <VStack align="start" spacing={1.5} minW={0}>
          <HStack spacing={2} flexWrap="wrap">
            <Heading size="md" letterSpacing="-0.02em">
              {dish.name}
            </Heading>
            {partial && <PartialBadge label="PARTIAL" />}
          </HStack>
          <Text fontSize="sm" color="app.muted">
            {ingredientCount} ingredient{ingredientCount === 1 ? "" : "s"}
            {missing.length > 0 ? ` · ${missing.length} missing nutrition` : ""}
          </Text>
        </VStack>
        <VStack align="flex-end" spacing={0} flexShrink={0}>
          <Text fontSize="2xl" fontWeight={750} letterSpacing="-0.03em" lineHeight={1}>
            {Math.round(dish.nutrition.calories)}
          </Text>
          <Text fontSize="2xs" color="app.muted" fontWeight={600} letterSpacing="0.06em">
            KCAL
          </Text>
        </VStack>
      </Flex>

      <MacroStrip nutrition={dish.nutrition} />

      <Box mt={5}>
        {ingredientCount === 0 ? (
          <Flex
            align="center"
            justify="center"
            py={6}
            borderTopWidth="1px"
            borderColor="app.border"
            color="app.muted"
            fontSize="sm"
          >
            All ingredients removed.
          </Flex>
        ) : (
          dish.ingredients.map((ingredient, ingredientIndex) => (
            <IngredientRow
              key={`${ingredient.name}-${ingredient.matched_fdc_id ?? "x"}-${ingredientIndex}`}
              ingredient={ingredient}
              onChangeWeight={(weightG) =>
                onWeightChange(dishIndex, ingredientIndex, weightG)
              }
              onRemove={() => onRemoveIngredient(dishIndex, ingredientIndex)}
            />
          ))
        )}
      </Box>
    </Box>
  );
}
