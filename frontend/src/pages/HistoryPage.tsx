import { useCallback, useEffect, useState } from "react";
import {
  Box,
  Button,
  Container,
  Flex,
  HStack,
  Heading,
  Spinner,
  Stack,
  Text,
  VStack,
} from "@chakra-ui/react";

import { ConfirmDialog } from "../components/ConfirmDialog";
import { HistoryCard } from "../components/history/HistoryCard";
import { AlertIcon, ClockIcon, TrashIcon, UploadIcon } from "../components/icons";
import { ROUTES, type Navigate } from "../hooks/useRoute";
import {
  RETAIN_DAYS,
  clearHistory,
  deleteHistoryEntry,
  groupHistory,
  listHistoryEntries,
  type HistoryEntry,
} from "../lib/history";

type LoadState = "loading" | "ready" | "error";

function LoadingState() {
  return (
    <Flex direction="column" align="center" justify="center" py={20} gap={3} color="app.muted">
      <Spinner color="brand.solid" thickness="3px" size="lg" />
      <Text fontSize="sm" fontWeight={600}>
        Loading your history…
      </Text>
    </Flex>
  );
}

function ErrorState({ onRetry }: { onRetry: () => void }) {
  return (
    <Flex
      direction="column"
      align="center"
      textAlign="center"
      py={14}
      px={6}
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
    >
      <Box as={AlertIcon} boxSize={8} color="red.400" />
      <Heading size="md" mt={3} letterSpacing="-0.02em">
        We couldn&apos;t load your history
      </Heading>
      <Text color="app.muted" fontSize="sm" mt={1} maxW="44ch">
        Browser storage may be unavailable — for example in a private window.
      </Text>
      <Button mt={5} variant="solid" onClick={onRetry}>
        Try again
      </Button>
    </Flex>
  );
}

function EmptyState({ onUpload }: { onUpload: () => void }) {
  return (
    <Flex
      direction="column"
      align="center"
      textAlign="center"
      py={{ base: 12, md: 20 }}
      px={6}
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="3xl"
      boxShadow="soft"
    >
      <Flex
        boxSize={14}
        borderRadius="2xl"
        bg="brand.soft"
        color="brand.softText"
        align="center"
        justify="center"
      >
        <ClockIcon boxSize={7} />
      </Flex>
      <Heading size="md" mt={4} letterSpacing="-0.02em">
        No analyses yet
      </Heading>
      <Text color="app.muted" fontSize="sm" mt={1} maxW="48ch">
        Every photo you analyze is saved here so you can revisit its nutrition breakdown.
      </Text>
      <Button mt={6} variant="solid" leftIcon={<UploadIcon boxSize={4} />} onClick={onUpload}>
        Analyze a photo
      </Button>
    </Flex>
  );
}

/** Dedicated history view: saved analyses grouped by date, stored in IndexedDB. */
export function HistoryPage({ navigate }: { navigate: Navigate }) {
  const [state, setState] = useState<LoadState>("loading");
  const [entries, setEntries] = useState<HistoryEntry[]>([]);
  const [pendingDelete, setPendingDelete] = useState<HistoryEntry | null>(null);
  const [clearOpen, setClearOpen] = useState(false);

  const load = useCallback(async () => {
    setState("loading");
    try {
      setEntries(await listHistoryEntries());
      setState("ready");
    } catch {
      setState("error");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    await deleteHistoryEntry(pendingDelete.id);
    setPendingDelete(null);
    await load();
  };

  const confirmClear = async () => {
    await clearHistory();
    setClearOpen(false);
    await load();
  };

  const groups = groupHistory(entries);

  return (
    <Container maxW="6xl" px={{ base: 4, md: 6 }} pb={{ base: 16, md: 24 }}>
      <Stack spacing={{ base: 6, md: 8 }} pt={{ base: 8, md: 12 }}>
        <Flex justify="space-between" align="flex-end" gap={4} flexWrap="wrap">
          <VStack align="start" spacing={1}>
            <Heading size={{ base: "xl", md: "2xl" }} letterSpacing="-0.03em">
              History
            </Heading>
            <Text color="app.muted" fontSize="sm">
              Saved on this device · kept for the last {RETAIN_DAYS} days.
            </Text>
          </VStack>
          {state === "ready" && entries.length > 0 && (
            <Button
              size="sm"
              variant="ghost"
              color="red.400"
              _hover={{ bg: "danger.soft" }}
              leftIcon={<TrashIcon boxSize={4} />}
              onClick={() => setClearOpen(true)}
            >
              Clear history
            </Button>
          )}
        </Flex>

        {state === "loading" && <LoadingState />}
        {state === "error" && <ErrorState onRetry={load} />}
        {state === "ready" && entries.length === 0 && (
          <EmptyState onUpload={() => navigate(ROUTES.upload)} />
        )}
        {state === "ready" && entries.length > 0 && (
          <Stack spacing={{ base: 6, md: 8 }}>
            {groups.map((group) => (
              <Box key={group.key}>
                <HStack spacing={3} mb={3}>
                  <Text
                    fontSize="2xs"
                    fontWeight={700}
                    letterSpacing="0.08em"
                    color="app.subtle"
                    textTransform="uppercase"
                  >
                    {group.label}
                  </Text>
                  <Box h="1px" flex={1} bg="app.border" />
                  <Text fontSize="2xs" color="app.subtle" fontWeight={600}>
                    {group.entries.length}
                  </Text>
                </HStack>
                <Stack spacing={3}>
                  {group.entries.map((entry) => (
                    <HistoryCard
                      key={entry.id}
                      entry={entry}
                      onOpen={() => navigate(`${ROUTES.results}?id=${entry.id}`)}
                      onDelete={() => setPendingDelete(entry)}
                    />
                  ))}
                </Stack>
              </Box>
            ))}
          </Stack>
        )}
      </Stack>

      <ConfirmDialog
        isOpen={pendingDelete !== null}
        onClose={() => setPendingDelete(null)}
        onConfirm={confirmDelete}
        title="Delete this analysis?"
        description="This removes the saved analysis and its edit history from this device. This can't be undone."
        confirmLabel="Delete"
      />
      <ConfirmDialog
        isOpen={clearOpen}
        onClose={() => setClearOpen(false)}
        onConfirm={confirmClear}
        title="Clear all history?"
        description="Every saved analysis on this device will be permanently removed. This can't be undone."
        confirmLabel="Clear history"
      />
    </Container>
  );
}
