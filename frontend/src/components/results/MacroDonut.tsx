import { Box, Flex, Text, useToken } from "@chakra-ui/react";

import type { NutritionValues } from "../../api";
import { macroRows } from "../../lib/macros";

type MacroDonutProps = {
  nutrition: NutritionValues;
  size?: number;
  thickness?: number;
  label?: string;
};

/** Elegant donut showing the calorie split across protein, carbs, and fat. */
export function MacroDonut({
  nutrition,
  size = 176,
  thickness = 16,
  label = "kcal",
}: MacroDonutProps) {
  const rows = macroRows(nutrition);
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  const [proteinColor, carbsColor, fatColor, trackColor] = useToken("colors", [
    rows[0].color,
    rows[1].color,
    rows[2].color,
    "app.borderStrong",
  ]);
  const colors = [proteinColor, carbsColor, fatColor];

  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  const safeTotal = total > 0 ? total : 1;

  let offset = 0;

  return (
    <Box position="relative" w={`${size}px`} h={`${size}px`} flexShrink={0}>
      <svg width={size} height={size} style={{ transform: "rotate(-90deg)" }} aria-hidden>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" strokeWidth={thickness} stroke={trackColor} />
        {total > 0 &&
          rows.map((row, index) => {
            const fraction = row.value / safeTotal;
            const dash = fraction * circumference;
            const circle = (
              <circle
                key={row.key}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                strokeWidth={thickness}
                stroke={colors[index]}
                strokeDasharray={`${dash} ${circumference - dash}`}
                strokeDashoffset={-offset}
              />
            );
            offset += dash;
            return circle;
          })}
      </svg>
      <Flex position="absolute" inset={0} direction="column" align="center" justify="center">
        <Text fontSize="3xl" fontWeight={750} letterSpacing="-0.03em" lineHeight={1}>
          {Math.round(nutrition.calories)}
        </Text>
        <Text fontSize="xs" color="app.muted" fontWeight={600} letterSpacing="0.06em">
          {label.toUpperCase()}
        </Text>
      </Flex>
    </Box>
  );
}
