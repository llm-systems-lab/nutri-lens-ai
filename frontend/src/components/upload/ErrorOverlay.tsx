import { Button, Flex, Text, VStack } from "@chakra-ui/react";

import { AlertIcon } from "../icons";

type ErrorOverlayProps = {
  message: string;
  /** `rejected` means the image itself was refused; retrying it is pointless. */
  kind?: "rejected" | "failed";
  onRetry?: () => void;
  onUploadAnother?: () => void;
};

/** Overlay shown on top of the photo when the analysis fails. */
export function ErrorOverlay({
  message,
  kind = "failed",
  onRetry,
  onUploadAnother,
}: ErrorOverlayProps) {
  const rejected = kind === "rejected";

  return (
    <Flex
      position="absolute"
      inset={0}
      role="alert"
      align="center"
      justify="center"
      bg="rgba(10,12,17,0.72)"
      backdropFilter="blur(6px)"
      color="white"
      px={6}
      textAlign="center"
    >
      <VStack spacing={3} maxW="360px">
        <Flex boxSize={11} borderRadius="full" bg="danger.soft" color="red.400" align="center" justify="center">
          <AlertIcon boxSize={6} />
        </Flex>
        <Text fontWeight={700} letterSpacing="-0.01em">
          {rejected ? "That's not a food image" : "Analysis didn't complete"}
        </Text>
        <Text fontSize="sm" color="rgba(255,255,255,0.82)">
          {message}
        </Text>
        {rejected
          ? onUploadAnother && (
              <Button size="sm" variant="solid" mt={1} onClick={onUploadAnother}>
                Upload another image
              </Button>
            )
          : onRetry && (
              <Button size="sm" variant="solid" mt={1} onClick={onRetry}>
                Try again
              </Button>
            )}
      </VStack>
    </Flex>
  );
}
