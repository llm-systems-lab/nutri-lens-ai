import { useEffect, useState } from "react";
import { Box, Button, Container, Stack } from "@chakra-ui/react";

import type { AnalysisResult } from "../api";
import { ResultsPanel } from "../components/results/ResultsPanel";
import { ArrowIcon } from "../components/icons";
import { ROUTES, type Navigate } from "../hooks/useRoute";
import { useResultEditor } from "../hooks/useResultEditor";
import { zeroNutrition } from "../lib/recalculate";
import { loadAnalysis } from "../lib/session";

const FALLBACK_RESULT: AnalysisResult = {
  filename: "",
  content_type: "",
  dishes: [],
  nutrition: zeroNutrition(),
  is_partial: false,
  missing_ingredients: [],
};

/** Dedicated results view, reading the persisted analysis and guarding direct visits. */
export function ResultsPage({ navigate }: { navigate: Navigate }) {
  const [stored] = useState(loadAnalysis);
  const editor = useResultEditor(stored?.result ?? FALLBACK_RESULT);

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
          <ResultsPanel
            result={editor.result}
            previewUrl={stored.imagePreview}
            isEdited={editor.isEdited}
            onWeightChange={editor.setWeight}
            onRemoveIngredient={editor.removeAt}
            onReset={editor.reset}
          />
        </Box>
      </Stack>
    </Container>
  );
}
