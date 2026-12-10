import { Box, Flex, HStack, Text, VStack } from "@chakra-ui/react";

import type { NutritionValues } from "../../api";
import { macroRows } from "../../lib/macros";

/** Legend of macro grams and their share of calories. */
export function MacroLegend({ nutrition }: { nutrition: NutritionValues }) {
  const rows = macroRows(nutrition);
  const total = rows.reduce((sum, row) => sum + row.value, 0) || 1;

  return (
    <VStack align="stretch" spacing={3} flex={1} minW="180px">
      {rows.map((row) => (
        <Flex key={row.key} justify="space-between" align="center" gap={4}>
          <HStack spacing={2.5}>
            <Box boxSize="10px" borderRadius="3px" bg={row.color} />
            <Text fontWeight={600}>{row.label}</Text>
          </HStack>
          <HStack spacing={3}>
            <Text fontWeight={750} letterSpacing="-0.01em">
              {Math.round(row.grams)}
              <Text as="span" fontSize="2xs" color="app.muted" fontWeight={600} ml={0.5}>
                g
              </Text>
            </Text>
            <Text fontSize="xs" color="app.muted" minW="34px" textAlign="right">
              {Math.round((row.value / total) * 100)}%
            </Text>
          </HStack>
        </Flex>
      ))}
    </VStack>
  );
}
