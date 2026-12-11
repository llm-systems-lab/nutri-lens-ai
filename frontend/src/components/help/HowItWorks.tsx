import { Box, Flex, Text, VStack } from "@chakra-ui/react";

import { CheckIcon, SparkIcon, UploadIcon } from "../icons";

const STEPS = [
  {
    icon: UploadIcon,
    title: "Upload a photo",
    body: "Drop a dish from the upload card — JPEG, PNG, or WebP up to 10 MB.",
  },
  {
    icon: SparkIcon,
    title: "The AI analyzes it",
    body: "A vision model suggests the dishes, ingredients, preparation states, weights, and rough nutrition. Treat every value as an estimate you can correct.",
  },
  {
    icon: CheckIcon,
    title: "Review, match & total up",
    body: "Add, rename, or remove ingredients to look them up in USDA FoodData Central; enter values manually when there's no match. Macros are tallied deterministically.",
  },
];

/** The "How it works" steps, shown inside the help drawer. */
export function HowItWorks() {
  return (
    <VStack align="stretch" spacing={6}>
      {STEPS.map((step, index) => (
        <Flex key={step.title} gap={4} align="flex-start">
          <Flex
            boxSize={11}
            flexShrink={0}
            borderRadius="xl"
            bg="brand.soft"
            color="brand.softText"
            align="center"
            justify="center"
          >
            <Box as={step.icon} boxSize={5} />
          </Flex>
          <VStack align="start" spacing={1}>
            <Text fontSize="2xs" fontWeight={800} color="app.subtle" letterSpacing="0.08em">
              STEP {index + 1}
            </Text>
            <Text fontWeight={700} letterSpacing="-0.01em">
              {step.title}
            </Text>
            <Text color="app.muted" fontSize="sm">
              {step.body}
            </Text>
          </VStack>
        </Flex>
      ))}
    </VStack>
  );
}
