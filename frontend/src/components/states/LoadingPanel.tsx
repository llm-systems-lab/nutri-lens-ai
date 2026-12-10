import { Box, Flex, Spinner, Text, VStack } from "@chakra-ui/react";

import { SparkIcon } from "../icons";
import { DashboardSkeleton } from "./DashboardSkeleton";

/** Polished loading state with a shimmering dashboard skeleton. */
export function LoadingPanel({ previewUrl }: { previewUrl: string | null }) {
  return (
    <Box
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
      p={{ base: 5, md: 7 }}
    >
      <Flex align="center" gap={3} mb={6}>
        <Flex boxSize={10} borderRadius="xl" bg="brand.soft" color="brand.softText" align="center" justify="center">
          <Spinner size="sm" color="brand.softText" thickness="2.5px" />
        </Flex>
        <VStack align="start" spacing={0}>
          <Text fontWeight={700} letterSpacing="-0.01em">
            Analyzing your plate
          </Text>
          <Text fontSize="sm" color="app.muted">
            Identifying ingredients and matching USDA nutrition…
          </Text>
        </VStack>
      </Flex>

      <DashboardSkeleton />

      {!previewUrl && (
        <Flex mt={6} gap={2} color="app.subtle" align="center">
          <SparkIcon boxSize={4} />
          <Text fontSize="xs">Tip: well-lit, top-down photos match best.</Text>
        </Flex>
      )}
    </Box>
  );
}
