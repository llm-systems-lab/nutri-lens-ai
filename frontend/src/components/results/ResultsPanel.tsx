import { Stack } from "@chakra-ui/react";

import type { AnalysisResult } from "../../api";
import { DishCard } from "./DishCard";
import { ResultHero } from "./ResultHero";

export function ResultsPanel({
  result,
  previewUrl,
}: {
  result: AnalysisResult;
  previewUrl: string | null;
}) {
  return (
    <Stack spacing={6}>
      <ResultHero result={result} previewUrl={previewUrl} />
      {result.dishes.map((dish, index) => (
        <DishCard key={`${dish.name}-${index}`} dish={dish} />
      ))}
    </Stack>
  );
}
