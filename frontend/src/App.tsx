import { Box, Container, Stack } from "@chakra-ui/react";

import { AppHeader } from "./components/AppHeader";
import { Hero } from "./components/Hero";
import { ResultsPanel } from "./components/results/ResultsPanel";
import { ErrorPanel } from "./components/states/ErrorPanel";
import { LoadingPanel } from "./components/states/LoadingPanel";
import { UploadPanel } from "./components/upload/UploadPanel";
import { useAnalyzer } from "./hooks/useAnalyzer";

export default function App() {
  const {
    previewUrl,
    status,
    error,
    result,
    hasResult,
    selectFile,
    analyze,
    retry,
  } = useAnalyzer();

  return (
    <Box minH="100vh" bg="app.bg">
      <AppHeader />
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

          {status === "loading" ? (
            <Box maxW="5xl" w="full" mx="auto">
              <LoadingPanel previewUrl={previewUrl} />
            </Box>
          ) : status === "error" && error ? (
            <Box maxW="5xl" w="full" mx="auto">
              <ErrorPanel message={error} onRetry={retry} />
            </Box>
          ) : hasResult && result ? (
            <Box maxW="5xl" w="full" mx="auto">
              <ResultsPanel result={result} previewUrl={previewUrl} />
            </Box>
          ) : null}
        </Stack>
      </Container>
    </Box>
  );
}
