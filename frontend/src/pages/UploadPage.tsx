import { useEffect, useRef } from "react";
import { Box, Container, Stack } from "@chakra-ui/react";

import { Hero } from "../components/Hero";
import { ErrorPanel } from "../components/states/ErrorPanel";
import { UploadPanel } from "../components/upload/UploadPanel";
import { useAnalyzer } from "../hooks/useAnalyzer";
import { ROUTES, type Navigate } from "../hooks/useRoute";
import { fileToPreviewDataUrl } from "../lib/image";
import { saveAnalysis } from "../lib/session";

/** Landing page: choose a photo, run the analysis, then hand off to `/results`. */
export function UploadPage({ navigate }: { navigate: Navigate }) {
  const { file, previewUrl, status, error, result, hasResult, selectFile, analyze, retry } =
    useAnalyzer();
  const handled = useRef(false);

  useEffect(() => {
    if (status !== "done" || !result || handled.current) return;
    handled.current = true;

    void (async () => {
      const imagePreview = file ? await fileToPreviewDataUrl(file).catch(() => null) : null;
      saveAnalysis({ result, imagePreview });
      navigate(ROUTES.results);
    })();
  }, [status, result, file, navigate]);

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
          />
        </Box>

        {status === "error" && error ? (
          <Box maxW="5xl" w="full" mx="auto">
            <ErrorPanel message={error} onRetry={retry} />
          </Box>
        ) : null}
      </Stack>
    </Container>
  );
}
