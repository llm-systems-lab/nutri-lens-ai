import { useEffect, useState } from "react";
import { Box, Button, Container, Stack } from "@chakra-ui/react";

import { ResultsPanel } from "../components/results/ResultsPanel";
import { ArrowIcon } from "../components/icons";
import { ROUTES, type Navigate } from "../hooks/useRoute";
import { loadAnalysis } from "../lib/session";

/** Dedicated results view, reading the persisted analysis and guarding direct visits. */
export function ResultsPage({ navigate }: { navigate: Navigate }) {
  const [stored] = useState(loadAnalysis);

  useEffect(() => {
    if (!stored) navigate(ROUTES.upload, { replace: true });
  }, [stored, navigate]);

  if (!stored) return null;

  return (
    <Container maxW="6xl" px={{ base: 4, md: 6 }} pb={{ base: 16, md: 24 }}>
      <Stack spacing={{ base: 6, md: 8 }} pt={{ base: 6, md: 10 }}>
        <Box>
          <Button
            variant="ghost"
            size="sm"
            leftIcon={<ArrowIcon boxSize={4} ml={-1} transform="rotate(180deg)" />}
            onClick={() => navigate(ROUTES.upload)}
          >
            Back to upload
          </Button>
        </Box>

        <Box maxW="5xl" w="full" mx="auto">
          <ResultsPanel result={stored.result} previewUrl={stored.imagePreview} />
        </Box>
      </Stack>
    </Container>
  );
}
