import { HStack, Progress, Text } from "@chakra-ui/react";

import { formatPercent } from "../../lib/format";

type ConfidenceMeterProps = {
  label: string;
  value: number;
  color: string;
};

export function ConfidenceMeter({ label, value, color }: ConfidenceMeterProps) {
  return (
    <HStack spacing={2}>
      <Text fontSize="2xs" color="app.subtle" fontWeight={600} minW="54px" textAlign="right">
        {label}
      </Text>
      <Progress
        value={value * 100}
        size="xs"
        w="56px"
        borderRadius="full"
        bg="surfaceSunken"
        sx={{ "& > div": { backgroundColor: color } }}
      />
      <Text fontSize="2xs" fontWeight={700} minW="30px">
        {formatPercent(value)}
      </Text>
    </HStack>
  );
}
