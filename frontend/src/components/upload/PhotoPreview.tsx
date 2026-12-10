import { Box, IconButton, Image } from "@chakra-ui/react";

import type { AnalysisErrorKind } from "../../api";
import { CloseIcon } from "../icons";
import { ErrorOverlay } from "./ErrorOverlay";
import { ProcessingOverlay } from "./ProcessingOverlay";

type PhotoPreviewProps = {
  url: string;
  onClear: () => void;
  loading?: boolean;
  error?: string | null;
  errorKind?: AnalysisErrorKind | null;
  onRetry?: () => void;
};

export function PhotoPreview({
  url,
  onClear,
  loading,
  error,
  errorKind,
  onRetry,
}: PhotoPreviewProps) {
  return (
    <Box position="relative" borderRadius="2xl" borderWidth="1px" borderColor="app.border" overflow="hidden">
      <Image
        src={url}
        alt="Selected food preview"
        w="full"
        maxH={{ base: "340px", md: "440px" }}
        objectFit="cover"
      />
      {error ? (
        <ErrorOverlay
          message={error}
          kind={errorKind ?? "failed"}
          onRetry={onRetry}
          onUploadAnother={onClear}
        />
      ) : loading ? (
        <ProcessingOverlay />
      ) : (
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
      )}
    </Box>
  );
}
