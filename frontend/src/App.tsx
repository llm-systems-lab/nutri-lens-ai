import { useEffect, useState } from "react";

import { ALLOWED_TYPES, MAX_FILE_SIZE, analyzeImage, type AnalysisResult } from "./api";

type Status = "idle" | "loading" | "error" | "done";

const ACCEPT = ALLOWED_TYPES.join(",");

export default function App() {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function selectFile(selected: File | null) {
    setResult(null);
    setError(null);

    if (!selected) {
      setFile(null);
      setStatus("idle");
      return;
    }
    if (!ALLOWED_TYPES.includes(selected.type)) {
      setFile(null);
      setStatus("error");
      setError("Unsupported file type. Use JPEG, PNG, or WebP.");
      return;
    }
    if (selected.size > MAX_FILE_SIZE) {
      setFile(null);
      setStatus("error");
      setError("File too large. Maximum size is 10 MB.");
      return;
    }

    setFile(selected);
    setStatus("idle");
  }

  async function analyze() {
    if (!file) return;
    setStatus("loading");
    setError(null);
    setResult(null);
    try {
      const data = await analyzeImage(file);
      setResult(data);
      setStatus("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
      setStatus("error");
    }
  }

  return (
    <main>
      <h1>NutriLens AI</h1>
      <p>Upload a food photo to get a nutritional analysis.</p>

      <input
        type="file"
        accept={ACCEPT}
        onChange={(event) => {
          const selected = event.target.files?.[0] ?? null;
          event.target.value = "";
          selectFile(selected);
        }}
      />

      {file && (
        <p>
          Selected: <strong>{file.name}</strong>
        </p>
      )}

      {previewUrl && (
        <div>
          <img src={previewUrl} alt="Selected preview" style={{ maxWidth: 320 }} />
        </div>
      )}

      <button type="button" onClick={analyze} disabled={!file || status === "loading"}>
        {status === "loading" ? "Analyzing…" : "Analyze"}
      </button>

      {status === "loading" && <p>Analyzing image…</p>}
      {status === "error" && error && <p role="alert">Error: {error}</p>}

      {status === "done" && result && (
        <section>
          <h2>Analysis for {result.filename}</h2>
          {result.dishes.map((dish) => (
            <article key={dish.name}>
              <h3>{dish.name}</h3>
              <ul>
                {dish.ingredients.map((ingredient) => (
                  <li key={ingredient.name}>
                    {ingredient.name} — {ingredient.estimated_weight_g} g ·{" "}
                    {Math.round(ingredient.confidence * 100)}% ·{" "}
                    {ingredient.nutrition
                      ? `${ingredient.nutrition.calories} kcal`
                      : "no USDA match"}
                  </li>
                ))}
              </ul>
              <p>
                Dish total: {dish.nutrition.calories} kcal · P {dish.nutrition.protein_g} g · C{" "}
                {dish.nutrition.carbs_g} g · F {dish.nutrition.fat_g} g
              </p>
            </article>
          ))}
          <p>
            <strong>
              Overall: {result.nutrition.calories} kcal · P {result.nutrition.protein_g} g · C{" "}
              {result.nutrition.carbs_g} g · F {result.nutrition.fat_g} g
            </strong>
          </p>
        </section>
      )}
    </main>
  );
}
