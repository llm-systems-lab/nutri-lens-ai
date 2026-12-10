import { Box, Button, Flex, HStack, Text, VStack } from "@chakra-ui/react";

import { AlertIcon } from "../icons";

export function ErrorPanel({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Box
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
      p={{ base: 5, md: 7 }}
      position="relative"
      overflow="hidden"
    >
      <Box position="absolute" inset={0} bg="danger.soft" opacity={0.5} />
      <Flex position="relative" gap={4} align="flex-start">
        <Flex boxSize={11} borderRadius="xl" bg="surface" color="red.500" align="center" justify="center" boxShadow="soft">
          <AlertIcon boxSize={6} />
        </Flex>
        <VStack align="start" spacing={2} flex={1}>
          <Text fontWeight={700} letterSpacing="-0.01em">
            Analysis didn&apos;t complete
          </Text>
          <Text color="app.muted" fontSize="sm">
            {message}
          </Text>
          <HStack pt={1}>
            <Button size="sm" variant="solid" onClick={onRetry}>
              Try again
            </Button>
          </HStack>
        </VStack>
      </Flex>
    </Box>
  );
}
