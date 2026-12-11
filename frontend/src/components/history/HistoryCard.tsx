import { Box, Flex, HStack, IconButton, Image, Tag, Text, VStack } from "@chakra-ui/react";

import type { NutritionValues } from "../../api";
import { isEditedEntry, type HistoryEntry } from "../../lib/history";
import { LogoMark, TrashIcon } from "../icons";

function entryTitle(entry: HistoryEntry): string {
  const dishes = entry.current?.dishes ?? [];
  if (dishes.length === 0) return entry.original?.filename || "Analysis";
  const first = dishes[0].name || "Dish";
  return dishes.length > 1 ? `${first} +${dishes.length - 1}` : first;
}

function formatWhen(timestamp: number): string {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

const EMPTY_NUTRITION: NutritionValues = { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 };

const MACRO_ITEMS: { key: string; label: string; color: string; pick: (n: NutritionValues) => number }[] = [
  { key: "protein", label: "P", color: "protein.500", pick: (n) => n.protein_g },
  { key: "carbs", label: "C", color: "carbs.500", pick: (n) => n.carbs_g },
  { key: "fat", label: "F", color: "fat.500", pick: (n) => n.fat_g },
];

type HistoryCardProps = {
  entry: HistoryEntry;
  onOpen: () => void;
  onDelete: () => void;
};

export function HistoryCard({ entry, onOpen, onDelete }: HistoryCardProps) {
  const nutrition = entry.current?.nutrition ?? EMPTY_NUTRITION;
  const edited = isEditedEntry(entry);
  const title = entryTitle(entry);

  return (
    <Flex
      role="button"
      tabIndex={0}
      aria-label={`Open analysis: ${title}`}
      onClick={onOpen}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onOpen();
        }
      }}
      align="center"
      gap={{ base: 3, md: 4 }}
      p={{ base: 3, md: 4 }}
      bg="surface"
      borderWidth="1px"
      borderColor="app.border"
      borderRadius="2xl"
      boxShadow="soft"
      cursor="pointer"
      transition="transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease"
      _hover={{ transform: "translateY(-2px)", boxShadow: "lifted", borderColor: "brand.300" }}
      _focusVisible={{ outline: "2px solid", outlineColor: "brand.solid", outlineOffset: "2px" }}
    >
      {entry.image ? (
        <Image
          src={entry.image}
          alt=""
          boxSize={{ base: "72px", md: "88px" }}
          borderRadius="xl"
          objectFit="cover"
          flexShrink={0}
        />
      ) : (
        <Flex
          boxSize={{ base: "72px", md: "88px" }}
          borderRadius="xl"
          bg="brand.soft"
          color="brand.softText"
          align="center"
          justify="center"
          flexShrink={0}
        >
          <LogoMark boxSize={7} />
        </Flex>
      )}

      <VStack align="start" spacing={1} flex={1} minW={0}>
        <HStack spacing={2} maxW="full">
          <Text fontWeight={700} letterSpacing="-0.01em" noOfLines={1}>
            {title}
          </Text>
          {edited && (
            <Tag
              size="sm"
              bg="lime.soft"
              color="lime.softText"
              fontWeight={700}
              fontSize="2xs"
              letterSpacing="0.03em"
              flexShrink={0}
            >
              EDITED
            </Tag>
          )}
        </HStack>
        <Text fontSize="xs" color="app.muted" fontWeight={600}>
          {formatWhen(entry.updatedAt)}
        </Text>
        <HStack spacing={3} flexWrap="wrap" mt={0.5}>
          {MACRO_ITEMS.map((item) => (
            <HStack key={item.key} spacing={1.5}>
              <Box boxSize="8px" borderRadius="full" bg={item.color} />
              <Text fontSize="2xs" fontWeight={700} color="app.muted">
                {item.label} {Math.round(item.pick(nutrition))}g
              </Text>
            </HStack>
          ))}
        </HStack>
      </VStack>

      <VStack align="flex-end" spacing={0.5} flexShrink={0}>
        <Text fontSize="xl" fontWeight={750} letterSpacing="-0.03em" lineHeight={1.1}>
          {Math.round(nutrition.calories)}
        </Text>
        <Text fontSize="2xs" color="app.muted" fontWeight={600} letterSpacing="0.06em">
          KCAL
        </Text>
        <IconButton
          aria-label={`Delete ${title}`}
          icon={<TrashIcon boxSize={4} />}
          size="xs"
          variant="ghost"
          color="app.muted"
          mt={1}
          _hover={{ color: "red.400", bg: "surfaceSunken" }}
          onClick={(event) => {
            event.stopPropagation();
            onDelete();
          }}
        />
      </VStack>
    </Flex>
  );
}
