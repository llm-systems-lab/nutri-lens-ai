import { Flex, IconButton, Image, Text, VStack } from "@chakra-ui/react";

import { formatFileSize } from "../../lib/format";
import { CloseIcon } from "../icons";

type CompactFileRowProps = {
  file: File | null;
  previewUrl: string;
  onPick: () => void;
  onClear: () => void;
};

export function CompactFileRow({ file, previewUrl, onPick, onClear }: CompactFileRowProps) {
  return (
    <Flex
      align="center"
      gap={4}
      p={3}
      borderRadius="2xl"
      bg="surfaceSunken"
      cursor="pointer"
      role="button"
      tabIndex={0}
      onClick={onPick}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") onPick();
      }}
    >
      <Image boxSize="64px" borderRadius="xl" objectFit="cover" src={previewUrl} alt="Selected food" />
      <VStack align="start" spacing={0} flex={1} minW={0}>
        <Text fontWeight={650} letterSpacing="-0.01em" noOfLines={1}>
          {file?.name}
        </Text>
        <Text fontSize="xs" color="app.muted">
          {file ? `${formatFileSize(file.size)} · ` : ""}click to replace
        </Text>
      </VStack>
      <IconButton
        aria-label="Remove photo"
        icon={<CloseIcon boxSize={4} />}
        variant="ghost"
        borderRadius="full"
        onClick={(event) => {
          event.stopPropagation();
          onClear();
        }}
      />
    </Flex>
  );
}
