import { Box, Tag, Text } from "@chakra-ui/react";

import type { MatchStatus } from "../../api";
import { AlertIcon, CheckIcon, InfoIcon } from "../icons";

const STATUS_STYLE: Record<MatchStatus, { label: string; color: string; bg: string }> = {
  matched: { label: "USDA match", color: "brand.softText", bg: "brand.soft" },
  ambiguous: { label: "Ambiguous", color: "carbs.600", bg: "warn.soft" },
  unmatched: { label: "No match", color: "app.subtle", bg: "surfaceSunken" },
};

const STATUS_ICON = {
  matched: CheckIcon,
  ambiguous: InfoIcon,
  unmatched: AlertIcon,
};

export function IngredientStatusTag({ status }: { status: MatchStatus }) {
  const style = STATUS_STYLE[status];
  const IconComponent = STATUS_ICON[status];

  return (
    <Tag size="sm" bg={style.bg} color={style.color} gap={1.5} px={2.5} py={1} flexShrink={0}>
      <Box as={IconComponent} boxSize={3.5} />
      <Text fontSize="2xs" fontWeight={700} letterSpacing="0.02em">
        {style.label}
      </Text>
    </Tag>
  );
}
