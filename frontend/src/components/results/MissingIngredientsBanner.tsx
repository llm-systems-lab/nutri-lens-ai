import { Box, Flex, Text, VStack } from "@chakra-ui/react";

import { AlertIcon } from "../icons";

export function MissingIngredientsBanner({ ingredients }: { ingredients: string[] }) {
  if (ingredients.length === 0) return null;

  return (
    <Flex gap={3} align="flex-start" bg="warn.soft" borderRadius="2xl" p={4}>
      <Box as={AlertIcon} boxSize={5} color="carbs.600" flexShrink={0} mt={0.5} />
      <VStack align="start" spacing={1}>
        <Text fontWeight={700} fontSize="sm" color="carbs.600">
          Some nutrition is missing
        </Text>
        <Text fontSize="xs" color="app.muted">
          Totals exclude: {ingredients.join(", ")}.
        </Text>
      </VStack>
    </Flex>
  );
}
