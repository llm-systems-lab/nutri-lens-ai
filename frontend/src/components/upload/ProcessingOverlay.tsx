import { Box, Flex, Text, VStack } from "@chakra-ui/react";

import { SparkIcon } from "../icons";

const SPIN = "nutrilens-spin 3.2s linear infinite";
const PULSE = "nutrilens-pulse 2.4s ease-in-out infinite";
const SPARK_PULSE = "nutrilens-pulse 1.8s ease-in-out infinite";

/** Translucent processing overlay shown over the photo while the analysis runs. */
export function ProcessingOverlay({
  label = "Analyzing and matching your photo…",
}: {
  label?: string;
}) {
  return (
    <Flex
      position="absolute"
      inset={0}
      role="status"
      aria-live="polite"
      aria-busy="true"
      align="center"
      justify="center"
      bg="rgba(10,12,17,0.62)"
      backdropFilter="blur(6px)"
      color="white"
      px={6}
      textAlign="center"
    >
      <VStack spacing={4}>
        <Box position="relative" boxSize="72px" display="grid" placeItems="center">
          <Box
            position="absolute"
            inset={0}
            borderRadius="full"
            bg="lime.400"
            opacity={0.18}
            animation={PULSE}
          />
          <Box
            position="absolute"
            inset="4px"
            borderRadius="full"
            borderWidth="2px"
            borderColor="brand.300"
            borderStyle="dashed"
            animation={SPIN}
          />
          <Box
            as={SparkIcon}
            boxSize="26px"
            color="lime.400"
            animation={SPARK_PULSE}
          />
        </Box>
        <Text fontSize="sm" fontWeight={600}>
          {label}
        </Text>
      </VStack>
    </Flex>
  );
}
