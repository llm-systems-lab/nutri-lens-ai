# NutriLens AI — Promptfoo evaluation

Minimal [Promptfoo](https://promptfoo.dev) setup that exercises the backend's
`POST /api/v1/analyze` endpoint end to end and asserts the response shape.

## Files

- `promptfooconfig.yaml` — provider, one test case (`frontend/food-images/4.jpg`), and assertions.
- `providers/nutrilens.py` — Python provider implementing `call_api(prompt, options, context)`.

The image is **reused in place** (`../frontend/food-images/4.jpg`), not copied.

## Prerequisites

Start the backend (it needs `GOOGLE_API_KEY` and `USDA_API_KEY` in `backend/.env` for real
analysis — see the repository root `README.md`):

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
npx promptfoo eval
npx promptfoo view          # optional: inspect results in the browser
```

Point at a different backend with the environment variable (default `http://localhost:8000`):

```bash
NUTRILENS_API_URL=http://127.0.0.1:8000 npx promptfoo eval
```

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

1. `is-json` — the output is valid JSON.
2. `has-dish-and-ingredient` — at least one dish and at least one ingredient.
3. `nutrition-fields-non-negative` — `calories`, `protein_g`, `carbs_g`, `fat_g` exist and are
   `>= 0` for the overall nutrition and every dish.
4. `valid-match-status` — every ingredient's `match_status` is `matched`, `unmatched`, or
   `ambiguous`.

> Note: `4.jpg` is expected to be a real food photo, so a live run should return HTTP `200`. A
> non-food image would return HTTP `422` (rejection), which this minimal case does not cover yet.
