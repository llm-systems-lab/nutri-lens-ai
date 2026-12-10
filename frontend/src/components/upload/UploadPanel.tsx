import { useRef } from "react";
import { Box, Button, FormControl, FormErrorMessage, HStack } from "@chakra-ui/react";

import type { AnalysisErrorKind } from "../../api";
import { useDropzone } from "../../hooks/useDropzone";
import { useUploadForm } from "../../hooks/useUploadForm";
import { ACCEPT } from "../../lib/upload";
import { ArrowIcon } from "../icons";
import { CompactFileRow } from "./CompactFileRow";
import { PhotoPreview } from "./PhotoPreview";
import { UploadDropzone } from "./UploadDropzone";

type UploadPanelProps = {
  previewUrl: string | null;
  hasResult: boolean;
  onFileChange: (file: File | null) => void;
  onSubmit: (file: File) => void;
  loading: boolean;
  error: string | null;
  errorKind: AnalysisErrorKind | null;
  onRetry: () => void;
};

export function UploadPanel({
  previewUrl,
  hasResult,
  onFileChange,
  onSubmit,
  loading,
  error,
  errorKind,
  onRetry,
}: UploadPanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const { errors, file, submit, selectFile, clear } = useUploadForm({ onFileChange, onSubmit });
  const { dragging, dropHandlers } = useDropzone((files) => selectFile(files?.[0] ?? null));
  const openPicker = () => inputRef.current?.click();

  const compact = hasResult && !!previewUrl;

  return (
    <Box
      as="form"
      onSubmit={submit}
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
      p={{ base: 4, md: compact ? 4 : 5 }}
      w="full"
    >
      <FormControl isInvalid={!!errors.file}>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          hidden
          onChange={(event) => {
            selectFile(event.target.files?.[0] ?? null);
            event.target.value = "";
          }}
        />

        {compact && previewUrl ? (
          <CompactFileRow file={file} previewUrl={previewUrl} onPick={openPicker} onClear={clear} />
        ) : file && previewUrl ? (
          <PhotoPreview
            url={previewUrl}
            onClear={clear}
            loading={loading}
            error={error}
            errorKind={errorKind}
            onRetry={onRetry}
          />
        ) : (
          <UploadDropzone dragging={dragging} dropHandlers={dropHandlers} onPick={openPicker} />
        )}

        <FormErrorMessage mt={3}>{errors.file?.message}</FormErrorMessage>
      </FormControl>

      <HStack mt={compact ? 3 : 5} spacing={3}>
        <Button
          type="submit"
          isLoading={loading}
          loadingText="Analyzing"
          isDisabled={!file || loading}
          rightIcon={<ArrowIcon boxSize={4} />}
          h={compact ? 10 : 12}
          px={6}
          flex={{ base: 1, md: "0 0 auto" }}
        >
          {hasResult ? "Analyze again" : "Analyze photo"}
        </Button>
        {file && !loading && !compact && (
          <Button type="button" variant="ghost" h={12} onClick={clear}>
            Clear
          </Button>
        )}
      </HStack>
    </Box>
  );
}
