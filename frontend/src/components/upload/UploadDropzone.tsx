import { Box, Flex, Text, VStack } from "@chakra-ui/react";
import type { DragEvent } from "react";

import { UploadIcon } from "../icons";

type UploadDropzoneProps = {
  dragging: boolean;
  dropHandlers: {
    onDragOver: (event: DragEvent<HTMLElement>) => void;
    onDragLeave: (event: DragEvent<HTMLElement>) => void;
    onDrop: (event: DragEvent<HTMLElement>) => void;
  };
  onPick: () => void;
};

export function UploadDropzone({ dragging, dropHandlers, onPick }: UploadDropzoneProps) {
  return (
    <Box
      role="button"
      tabIndex={0}
      onClick={onPick}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") onPick();
      }}
      {...dropHandlers}
      cursor="pointer"
      borderRadius="2xl"
      borderWidth="2px"
      borderStyle="dashed"
      borderColor={dragging ? "brand.solid" : "app.borderStrong"}
      bg={dragging ? "brand.soft" : "surfaceSunken"}
      transition="all 0.18s ease"
      _hover={{ borderColor: "brand.solid" }}
      minH={{ base: "220px", md: "260px" }}
    >
      <Flex
        direction="column"
        align="center"
        justify="center"
        minH="inherit"
        h="full"
        gap={4}
        p={8}
        textAlign="center"
      >
        <Flex boxSize={16} borderRadius="2xl" bg="brand.soft" color="brand.softText" align="center" justify="center">
          <UploadIcon boxSize={7} />
        </Flex>
        <VStack spacing={1}>
          <Text fontWeight={700} fontSize="lg" letterSpacing="-0.01em">
            Drop a food photo
          </Text>
          <Text color="app.muted" fontSize="sm" maxW="22rem">
            or click to browse. JPEG, PNG, or WebP up to 10 MB.
          </Text>
        </VStack>
      </Flex>
    </Box>
  );
}
