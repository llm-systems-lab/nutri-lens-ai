import { Box, IconButton, Image } from "@chakra-ui/react";

import { CloseIcon } from "../icons";

export function PhotoPreview({ url, onClear }: { url: string; onClear: () => void }) {
  return (
    <Box position="relative" borderRadius="2xl" borderWidth="1px" borderColor="app.border" overflow="hidden">
      <Image
        src={url}
        alt="Selected food preview"
        w="full"
        maxH={{ base: "340px", md: "440px" }}
        objectFit="cover"
      />
      <IconButton
        aria-label="Remove photo"
        icon={<CloseIcon boxSize={4} />}
        size="sm"
        borderRadius="full"
        position="absolute"
        top={3}
        right={3}
        bg="rgba(10,12,17,0.6)"
        color="white"
        backdropFilter="blur(8px)"
        _hover={{ bg: "rgba(10,12,17,0.82)" }}
        onClick={onClear}
      />
    </Box>
  );
}
