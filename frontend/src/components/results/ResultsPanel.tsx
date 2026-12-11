import { Box, Button, Flex, HStack, Stack, Text } from "@chakra-ui/react";

import type { AnalysisResult, NutritionValues } from "../../api";
import { PencilIcon, UndoIcon } from "../icons";
import { DishCard } from "./DishCard";
import { ResultHero } from "./ResultHero";

type ResultsPanelProps = {
  result: AnalysisResult;
  previewUrl: string | null;
  isEdited: boolean;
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
  onReset: () => void;
};

export function ResultsPanel({
  result,
  previewUrl,
  isEdited,
  pending,
  onWeightChange,
  onRename,
  onRemoveIngredient,
  onAddIngredient,
  onRetryLookup,
  onSetManualNutrition,
  onClearNutrition,
  onReset,
}: ResultsPanelProps) {
  return (
    <Stack spacing={6}>
      {isEdited && (
        <Flex
          justify="space-between"
          align="center"
          gap={3}
          flexWrap="wrap"
          bg="brand.soft"
          borderWidth="1px"
          borderColor="brand.300"
          borderRadius="2xl"
          px={4}
          py={3}
        >
          <HStack spacing={2.5} align="flex-start">
            <Box as={PencilIcon} boxSize={4} color="brand.softText" mt={0.5} />
            <Box>
              <Text fontWeight={700} fontSize="sm" color="brand.softText">
                Results modified
              </Text>
              <Text fontSize="xs" color="app.muted">
                Ingredients added, renamed, or removed — totals recalculated.
              </Text>
            </Box>
          </HStack>
          <Button
            size="sm"
            variant="solid"
            leftIcon={<UndoIcon boxSize={4} />}
            onClick={onReset}
            flexShrink={0}
          >
            Reset changes
          </Button>
        </Flex>
      )}

      <ResultHero result={result} previewUrl={previewUrl} />

      {result.dishes.map((dish, dishIndex) => (
        <DishCard
          key={`${dish.name}-${dishIndex}`}
          dish={dish}
          dishIndex={dishIndex}
          pending={pending}
          onWeightChange={onWeightChange}
          onRename={onRename}
          onRemoveIngredient={onRemoveIngredient}
          onAddIngredient={onAddIngredient}
          onRetryLookup={onRetryLookup}
          onSetManualNutrition={onSetManualNutrition}
          onClearNutrition={onClearNutrition}
        />
      ))}
    </Stack>
  );
}
