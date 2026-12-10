import { useCallback, useState } from "react";

import {
  AnalysisRequestError,
  analyzeImage,
  type AnalysisErrorKind,
  type AnalysisResult,
} from "../api";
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
      const data = await analyzeImage(target);
      setResult(data);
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
