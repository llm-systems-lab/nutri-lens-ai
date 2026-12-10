import { Text } from "@chakra-ui/react";

export function PartialBadge({ label = "PARTIAL RESULT" }: { label?: string }) {
  return (
    <Text
      as="span"
      fontSize="2xs"
      fontWeight={700}
      color="carbs.600"
      bg="warn.soft"
      px={2.5}
      py={1}
      borderRadius="full"
      letterSpacing="0.03em"
      flexShrink={0}
    >
      {label}
    </Text>
  );
}
