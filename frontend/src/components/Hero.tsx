import { Heading, HStack, Text, VStack } from "@chakra-ui/react";

import { SparkIcon } from "./icons";

export function Hero() {
  return (
    <VStack align="center" textAlign="center" spacing={4}>
      <HStack bg="lime.soft" color="lime.softText" px={3} py={1.5} borderRadius="full" spacing={2}>
        <SparkIcon boxSize={4} />
        <Text fontSize="2xs" fontWeight={700} letterSpacing="0.08em">
          AI PHOTO NUTRITION
        </Text>
      </HStack>
      <Heading
        as="h1"
        size={{ base: "2xl", md: "4xl" }}
        letterSpacing="-0.035em"
        lineHeight="1.06"
        maxW="22ch"
      >
        See the nutrition in every plate.
      </Heading>
      <Text color="app.muted" fontSize={{ base: "md", md: "lg" }} maxW="52ch">
        Upload a food photo and NutriLens estimates the dish, ingredients, and nutrition — then
        lets you review, refine, and match each ingredient to USDA data.
      </Text>
    </VStack>
  );
}
