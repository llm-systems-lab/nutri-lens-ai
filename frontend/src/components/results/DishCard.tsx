import { Box, Button, Flex, Heading, HStack, Text, VStack } from "@chakra-ui/react";

import type { AnalyzedDish, NutritionValues } from "../../api";
import { PlusIcon } from "../icons";
import { IngredientRow } from "./IngredientRow";
import { MacroStrip } from "./MacroStrip";
import { PartialBadge } from "./PartialBadge";

type DishCardProps = {
  dish: AnalyzedDish;
  dishIndex: number;
  pending: Record<string, boolean>;
  onWeightChange: (dishIndex: number, ingredientIndex: number, weightG: number) => void;
  onRename: (dishIndex: number, ingredientIndex: number, name: string) => void;
  onRemoveIngredient: (dishIndex: number, ingredientIndex: number) => void;
  onAddIngredient: (dishIndex: number) => void;
  onRetryLookup: (dishIndex: number, ingredientIndex: number) => void;
  onSetManualNutrition: (
    dishIndex: number,
    ingredientIndex: number,
    values: NutritionValues,
  ) => void;
  onClearNutrition: (dishIndex: number, ingredientIndex: number) => void;
};

export function DishCard({
  dish,
  dishIndex,
  pending,
  onWeightChange,
  onRename,
  onRemoveIngredient,
  onAddIngredient,
  onRetryLookup,
  onSetManualNutrition,
  onClearNutrition,
}: DishCardProps) {
  const missing = dish.missing_ingredients ?? [];
  const partial = dish.is_partial ?? missing.length > 0;
  const ingredientCount = dish.ingredients.length;
  const nutrition = dish.nutrition ?? { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 };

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
            {Math.round(nutrition.calories)}
          </Text>
          <Text fontSize="2xs" color="app.muted" fontWeight={600} letterSpacing="0.06em">
            KCAL
          </Text>
        </VStack>
      </Flex>

      <MacroStrip nutrition={nutrition} />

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
            No ingredients yet — add one below.
          </Flex>
        ) : (
          dish.ingredients.map((ingredient, ingredientIndex) => (
            <IngredientRow
              key={ingredient.id ?? `${ingredient.name}-${ingredientIndex}`}
              ingredient={ingredient}
              lookupLoading={pending[`${dishIndex}:${ingredientIndex}`] === true}
              onChangeWeight={(weightG) => onWeightChange(dishIndex, ingredientIndex, weightG)}
              onRename={(name) => onRename(dishIndex, ingredientIndex, name)}
              onRemove={() => onRemoveIngredient(dishIndex, ingredientIndex)}
              onRetryLookup={() => onRetryLookup(dishIndex, ingredientIndex)}
              onSetManualNutrition={(values) =>
                onSetManualNutrition(dishIndex, ingredientIndex, values)
              }
              onClearNutrition={() => onClearNutrition(dishIndex, ingredientIndex)}
            />
          ))
        )}
      </Box>

      <Button
        mt={4}
        size="sm"
        variant="ghost"
        leftIcon={<PlusIcon boxSize={4} />}
        alignSelf="flex-start"
        color="brand.softText"
        _hover={{ bg: "brand.soft" }}
        onClick={() => onAddIngredient(dishIndex)}
      >
        Add ingredient
      </Button>
    </Box>
  );
}
