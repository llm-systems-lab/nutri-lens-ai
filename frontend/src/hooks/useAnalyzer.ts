import { useCallback, useState } from "react";

import {
  AnalysisRequestError,
  analyzeImage,
  type AnalysisErrorKind,
  type AnalysisResult,
} from "../api";
import { ensureIngredientIds, recalcResult } from "../lib/recalculate";
import { useObjectUrl } from "./useObjectUrl";

export type AnalyzeStatus = "idle" | "loading" | "error" | "done";

/** Owns the analyze flow: selected file, preview URL, request state, and result. */
export function useAnalyzer() {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<AnalyzeStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [errorKind, setErrorKind] = useState<AnalysisErrorKind | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const previewUrl = useObjectUrl(file);

  const selectFile = useCallback((next: File | null) => {
    setFile(next);
    if (next) {
      setResult(null);
      setError(null);
      setErrorKind(null);
      setStatus("idle");
    }
  }, []);

  const analyze = useCallback(async (target: File) => {
    setStatus("loading");
    setError(null);
    setErrorKind(null);
    setResult(null);
    try {
      // The vision agent returns the complete initial analysis, including its own nutrition
      // estimates. It is preserved exactly as returned; the only deterministic work here is
      // scaling those per-100 g estimates to totals for the given weights.
      const analyzed = await analyzeImage(target);
      setResult(recalcResult(ensureIngredientIds(analyzed)));
      setStatus("done");
    } catch (err) {
      if (err instanceof AnalysisRequestError) {
        setError(err.message);
        setErrorKind(err.kind);
      } else {
        setError(err instanceof Error ? err.message : "Something went wrong.");
        setErrorKind("failed");
      }
      setStatus("error");
    }
  }, []);

  const retry = useCallback(() => {
    if (file) void analyze(file);
  }, [file, analyze]);

  return {
    file,
    previewUrl,
    status,
    error,
    errorKind,
    result,
    hasResult: status === "done" && result !== null,
    selectFile,
    analyze,
    retry,
  };
}
