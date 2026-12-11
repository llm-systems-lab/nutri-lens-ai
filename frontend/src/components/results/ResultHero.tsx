import { Box, Flex, Heading, Image, Text, VStack } from "@chakra-ui/react";

import type { AnalysisResult } from "../../api";
import { zeroNutrition } from "../../lib/recalculate";
import { MacroDonut } from "./MacroDonut";
import { MacroLegend } from "./MacroLegend";
import { MissingIngredientsBanner } from "./MissingIngredientsBanner";
import { PartialBadge } from "./PartialBadge";

export function ResultHero({
  result,
  previewUrl,
}: {
  result: AnalysisResult;
  previewUrl: string | null;
}) {
  const missing = result.missing_ingredients ?? [];
  const partial = result.is_partial ?? missing.length > 0;
  const dishCount = result.dishes.length;
  const nutrition = result.nutrition ?? zeroNutrition();

  return (
    <Box
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
      p={{ base: 5, md: 7 }}
    >
      <Flex direction={{ base: "column", md: "row" }} gap={{ base: 6, md: 7 }} align="stretch">
        {previewUrl && (
          <Box
            w={{ base: "full", md: "300px" }}
            flexShrink={0}
            borderRadius="2xl"
            overflow="hidden"
            borderWidth="1px"
            borderColor="app.border"
            boxShadow="inset"
          >
            <Image
              src={previewUrl}
              alt="Analyzed food"
              w="full"
              h={{ base: "240px", md: "full" }}
              maxH="420px"
              objectFit="cover"
            />
          </Box>
        )}

        <Flex direction="column" flex={1} gap={5} minW={0}>
          <Flex justify="space-between" align="flex-start" gap={4}>
            <VStack align="start" spacing={1}>
              <Heading size="lg" letterSpacing="-0.025em">
                Your analysis
              </Heading>
              <Text color="app.muted" fontSize="sm" noOfLines={1}>
                {result.filename} · {dishCount} dish{dishCount === 1 ? "" : "es"}
              </Text>
            </VStack>
            {partial && <PartialBadge />}
          </Flex>

          <Flex gap={{ base: 5, md: 7 }} align="center" flexWrap="wrap">
            <MacroDonut nutrition={nutrition} />
            <MacroLegend nutrition={nutrition} />
          </Flex>

          {partial && <MissingIngredientsBanner ingredients={missing} />}
        </Flex>
      </Flex>
    </Box>
  );
}
