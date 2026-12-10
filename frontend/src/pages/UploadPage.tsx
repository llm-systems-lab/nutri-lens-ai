import { useEffect, useRef } from "react";
import { Box, Container, Stack, useToast } from "@chakra-ui/react";

import { Hero } from "../components/Hero";
import { UploadPanel } from "../components/upload/UploadPanel";
import { useAnalyzer } from "../hooks/useAnalyzer";
import { ROUTES, type Navigate } from "../hooks/useRoute";
import { addHistoryEntry } from "../lib/history";
import { fileToPreviewDataUrl } from "../lib/image";
import { saveAnalysis } from "../lib/session";

/** Landing page: choose a photo, run the analysis, then hand off to `/results`. */
export function UploadPage({ navigate }: { navigate: Navigate }) {
  const { file, previewUrl, status, error, errorKind, result, hasResult, selectFile, analyze, retry } =
    useAnalyzer();
  const handled = useRef(false);
  const toast = useToast();

  useEffect(() => {
    if (status !== "done" || !result || handled.current) return;
    handled.current = true;

    void (async () => {
      const imagePreview = file ? await fileToPreviewDataUrl(file).catch(() => null) : null;
      saveAnalysis({ result, imagePreview });
      const entry = await addHistoryEntry({ original: result, current: result, image: imagePreview });
      // Tie the results view to its history entry so edits persist there.
      navigate(entry ? `${ROUTES.results}?id=${entry.id}` : ROUTES.results);
    })();
  }, [status, result, file, navigate]);

  useEffect(() => {
    if (status !== "error" || !error) return;
    const rejected = errorKind === "rejected";
    toast({
      title: rejected ? "That's not a food image" : "Analysis failed",
      description: error,
      status: rejected ? "warning" : "error",
      duration: 8000,
      isClosable: true,
      position: "top",
    });
  }, [status, error, errorKind, toast]);

  return (
    <Container maxW="6xl" px={{ base: 4, md: 6 }} pb={{ base: 16, md: 24 }}>
      <Stack spacing={{ base: 8, md: 10 }} pt={{ base: 8, md: 14 }}>
        <Hero />

        <Box maxW="640px" w="full" mx="auto">
          <UploadPanel
            previewUrl={previewUrl}
            hasResult={hasResult}
            onFileChange={selectFile}
            onSubmit={analyze}
            loading={status === "loading"}
            error={status === "error" ? error : null}
            errorKind={status === "error" ? errorKind : null}
            onRetry={retry}
          />
        </Box>
      </Stack>
    </Container>
  );
}
