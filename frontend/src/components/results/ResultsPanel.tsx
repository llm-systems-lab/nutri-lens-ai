import { Box, Button, Flex, HStack, Stack, Text } from "@chakra-ui/react";

import type { AnalysisResult } from "../../api";
import { PencilIcon, UndoIcon } from "../icons";
import { DishCard } from "./DishCard";
import { ResultHero } from "./ResultHero";

type ResultsPanelProps = {
  result: AnalysisResult;
  previewUrl: string | null;
  isEdited: boolean;
  onWeightChange: (dishIndex: number, ingredientIndex: number, weightG: number) => void;
  onRemoveIngredient: (dishIndex: number, ingredientIndex: number) => void;
  onReset: () => void;
};

export function ResultsPanel({
  result,
  previewUrl,
  isEdited,
  onWeightChange,
  onRemoveIngredient,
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
                Weights edited or ingredients removed — totals recalculated.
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
          onWeightChange={onWeightChange}
          onRemoveIngredient={onRemoveIngredient}
        />
      ))}
    </Stack>
  );
}
