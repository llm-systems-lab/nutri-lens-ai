import { useEffect, useState } from "react";
import { Box, Button, Container, Flex, Spinner, Stack, Text } from "@chakra-ui/react";

import type { AnalysisResult } from "../api";
import { ResultsPanel } from "../components/results/ResultsPanel";
import { AlertIcon, ArrowIcon } from "../components/icons";
import { ROUTES, type Navigate } from "../hooks/useRoute";
import { useResultEditor } from "../hooks/useResultEditor";
import { getHistoryEntry } from "../lib/history";
import { zeroNutrition } from "../lib/recalculate";
import { clearEditedResult, loadAnalysis, saveAnalysis, saveEditedResult } from "../lib/session";

const FALLBACK_RESULT: AnalysisResult = {
  filename: "",
  content_type: "",
  dishes: [],
  nutrition: zeroNutrition(),
  is_partial: false,
  missing_ingredients: [],
};

function readHistoryId(search: string): string | null {
  const id = new URLSearchParams(search).get("id");
  return id && id.length > 0 ? id : null;
}

function sameResult(a: AnalysisResult, b: AnalysisResult): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

/** Dedicated results view, reading the persisted analysis and guarding direct visits. */
export function ResultsPage({ navigate, search }: { navigate: Navigate; search: string }) {
  const historyId = readHistoryId(search);
  const [loading, setLoading] = useState(historyId !== null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    if (!historyId) return;
    let cancelled = false;
    setLoading(true);
    setMissing(false);

    void (async () => {
      let entry = null;
      try {
        entry = await getHistoryEntry(historyId);
      } catch {
        entry = null;
      }
      if (cancelled) return;
      if (!entry) {
        setMissing(true);
        setLoading(false);
        return;
      }
      // Mirror the saved analysis into the sessionStorage flow so a refresh keeps working.
      saveAnalysis({ result: entry.original, imagePreview: entry.image });
      if (sameResult(entry.current, entry.original)) {
        clearEditedResult();
      } else {
        saveEditedResult(entry.current);
      }
      setLoading(false);
    })();

    return () => {
      cancelled = true;
    };
  }, [historyId]);

  if (historyId && loading) {
    return (
      <Flex direction="column" align="center" justify="center" py={24} gap={3} color="app.muted">
        <Spinner color="brand.solid" thickness="3px" size="lg" />
        <Text fontSize="sm" fontWeight={600}>
          Loading analysis…
        </Text>
      </Flex>
    );
  }

  if (historyId && missing) {
    return (
      <Container maxW="6xl" px={{ base: 4, md: 6 }} py={{ base: 12, md: 20 }}>
        <Flex
          direction="column"
          align="center"
          textAlign="center"
          bg="surface"
          borderWidth="1px"
          borderColor="app.border"
          borderRadius="3xl"
          boxShadow="soft"
          py={14}
          px={6}
        >
          <Box as={AlertIcon} boxSize={8} color="carbs.600" />
          <Text fontWeight={750} fontSize="lg" mt={3} letterSpacing="-0.02em">
            This analysis is no longer available
          </Text>
          <Text color="app.muted" fontSize="sm" mt={1} maxW="44ch">
            It may have been deleted from your history.
          </Text>
          <Stack direction={{ base: "column", sm: "row" }} spacing={3} mt={6}>
            <Button variant="solid" onClick={() => navigate(ROUTES.history)}>
              View history
            </Button>
            <Button variant="ghost" onClick={() => navigate(ROUTES.upload)}>
              Analyze a photo
            </Button>
          </Stack>
        </Flex>
      </Container>
    );
  }

  return <ResultsEditor navigate={navigate} historyId={historyId} />;
}

function ResultsEditor({ navigate, historyId }: { navigate: Navigate; historyId: string | null }) {
  const [stored] = useState(loadAnalysis);
  const editor = useResultEditor(stored?.result ?? FALLBACK_RESULT, historyId);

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
            onClick={() => navigate(historyId ? ROUTES.history : ROUTES.upload)}
          >
            {historyId ? "Back to history" : "Back to upload"}
          </Button>
        </Box>

        <Box maxW="5xl" w="full" mx="auto">
          <ResultsPanel
            result={editor.result}
            previewUrl={stored.imagePreview}
            isEdited={editor.isEdited}
            pending={editor.pending}
            onWeightChange={editor.setWeight}
            onRename={editor.renameAt}
            onRemoveIngredient={editor.removeAt}
            onAddIngredient={editor.addAt}
            onRetryLookup={editor.relookupAt}
            onSetManualNutrition={editor.setManual}
            onClearNutrition={editor.clearNutritionAt}
            onReset={editor.reset}
          />
        </Box>
      </Stack>
    </Container>
  );
}
