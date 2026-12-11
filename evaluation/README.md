# NutriLens AI — Promptfoo evaluation

Promptfoo setup that exercises the backend's `POST /api/v1/analyze` endpoint over the five
Nutrition5k samples in `dataset/` and asserts the response shape plus dish/ingredient
identification.

This evaluation covers the **image analysis** only. Exact weight, calorie, and macro accuracy is
**not** enforced — the vision agent's weights and nutrition are estimates. Deterministic USDA
matching and nutrition-scaling tests live with the backend unit tests (`backend/tests`) and are
kept separate from this image evaluation.

## Files

- `promptfooconfig.yaml` — provider, the five test cases, and the shared assertions.
- `providers/nutrilens.py` — Python provider implementing `call_api(prompt, options, context)`.
- `assertions/nutrition5k.py` — custom dish/ingredient identification assertions.
- `tests/test_dish_identification.py` — pytest regression tests for the assertion logic
  (skipping when there is no dish-level ground truth, and channel separation).
- `dataset/metadata.csv` — Nutrition5k metadata: image id, filename, source, expected dishes,
  expected ingredients, and notes.
- `dataset/images/` — the Nutrition5k sample images.

## Prerequisites

Start the backend (it needs `GOOGLE_API_KEY` in `backend/.env` for real analysis — see the
repository root `README.md`):

```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
# health: GET http://localhost:8000/health
```

Promptfoo is already pinned in this folder (`package.json`: `promptfoo@^0.127.0`). Install its
dependencies once (no Python dependencies are added):

```bash
cd evaluation
yarn install        # only if node_modules/ is missing
```

## Run the evaluation

From the `evaluation/` directory (uses the local pinned promptfoo):

```bash
cd evaluation
npx promptfoo validate config          # validate the config without running
npx promptfoo eval
npx promptfoo view                     # optional: inspect results in the browser
```

Point at a different backend with the environment variable (default `http://localhost:8000`):

```bash
NUTRILENS_API_URL=http://127.0.0.1:8000 npx promptfoo eval
```

## Dataset metadata

`dataset/metadata.csv` has one row per sample with these columns:

| Column                 | Meaning                                                       |
| ---------------------- | ------------------------------------------------------------- |
| `image_id`             | Nutrition5k image id (e.g. `dish_1557861837`)                 |
| `filename`             | Image file name under `dataset/images/`                       |
| `source`               | Dataset the sample comes from (`Nutrition5k`)                 |
| `expected_dishes`      | **Genuine dish-level** labels (`;`-separated); empty when the sample has no dish-level ground truth |
| `expected_ingredients` | Ingredient-level labels (`;`-separated)                       |
| `notes`                | Free-form context about the plate/grouping                    |

`expected_dishes` and `expected_ingredients` are kept strictly separate. Nutrition5k labels foods
at the ingredient level and does not name dishes, so `expected_dishes` is empty for every current
sample and dish identification is skipped for them (see below); it never falls back to ingredient
labels.

The same values are mirrored in the `tests:` vars of `promptfooconfig.yaml` so each sample is
self-contained when run.

## How the provider works

- Implements Promptfoo's `call_api(prompt, options, context)` interface.
- Reads the image path from the test variable `image` (resolved relative to this `evaluation/`
  directory when not absolute).
- Sends it as multipart form field `file` to `POST {NUTRILENS_API_URL}/api/v1/analyze`.
- Uses a **300-second** timeout and returns the API's JSON response as `output`.
- Uses only the Python standard library and never calls Gemini directly — the backend does.

Errors (unreachable backend, HTTP error, missing image) are returned as `{"error": ...}`, which
fails the assertions.

## Assertions

1. `valid-json` — the output is valid JSON.
2. `valid-response-schema` — `filename`/`content_type` are strings, `dishes` is an array, and each
   dish/ingredient carries `name`, `estimated_weight_g`, and in-range confidences.
3. `food-image-accepted` — a food photo is accepted (no error/rejection) and yields at least one
   dish.
4. `gemini-estimates-valid` — the agent's estimates are valid **when provided**: every
   `estimated_weight_g` is positive and any `nutrition_per_100g` uses non-negative values.
5. `dish-identification` — genuine dish-level labels (`expected_dishes`) matched against the
   returned dish names (precision/recall). When `expected_dishes` is empty the sample has no
   reliable dish-level ground truth, so the check is **skipped** (reported as a pass with a
   `SKIPPED` reason); it never scores the returned dishes against ingredient labels.
6. `ingredient-identification` — `expected_ingredients` matched against the returned ingredient
   names (precision/recall), evaluated independently of `expected_dishes`.

> Note: `POST /api/v1/analyze` returns the vision agent's complete initial analysis (dishes,
> ingredients, weights, and its own nutrition estimates) and does not compute totals; USDA
> matching and calorie/macro totals happen in the client, so weight/calorie/macro accuracy is not
> asserted here. The five sampled photos are expected to be real food images, so a live run
> should return HTTP `200`; a non-food image would return HTTP `422` (rejection).

## Regression tests

The assertion logic has pytest regression tests (no new dependencies; pytest comes from the
backend environment). Run them from the backend directory:

```bash
cd backend
uv run pytest ../evaluation/tests -q
```

They cover the metadata cases: dish identification is skipped (not failed) when `expected_dishes`
is absent or empty, genuine dish-level labels are evaluated against dish names, and the dish and
ingredient channels stay strictly separate (ingredient labels are never used as expected dishes).
