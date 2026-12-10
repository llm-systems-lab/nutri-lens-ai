import { Box, Flex, HStack, Text, useToken } from "@chakra-ui/react";

import type { NutritionValues } from "../../api";
import { macroRows } from "../../lib/macros";

/** Segmented macro bar with an inline legend of grams per macro. */
export function MacroStrip({
  nutrition,
  showLegend = true,
}: {
  nutrition: NutritionValues;
  showLegend?: boolean;
}) {
  const rows = macroRows(nutrition);
  const colors = useToken(
    "colors",
    rows.map((row) => row.color),
  );
  const total = rows.reduce((sum, row) => sum + row.value, 0) || 1;

  return (
    <Box>
      <Flex h="9px" borderRadius="full" overflow="hidden" bg="surfaceSunken">
        {rows.map((row, index) => (
          <Box
            key={row.key}
            w={`${(row.value / total) * 100}%`}
            bg={colors[index]}
            transition="width 0.4s ease"
          />
        ))}
      </Flex>
      {showLegend && (
        <HStack mt={3} spacing={5} flexWrap="wrap">
          {rows.map((row, index) => (
            <HStack key={row.key} spacing={2}>
              <Box boxSize="9px" borderRadius="full" bg={colors[index]} />
              <Text fontSize="xs" color="app.muted" fontWeight={600}>
                {row.label}
              </Text>
              <Text fontSize="xs" fontWeight={700}>
                {Math.round(row.grams)}g
              </Text>
            </HStack>
          ))}
        </HStack>
      )}
    </Box>
  );
}
