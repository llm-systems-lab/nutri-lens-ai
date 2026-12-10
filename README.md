# NutriLens AI

Monorepo for the NutriLens AI application.

- `frontend/` — React + TypeScript + Vite (managed with **Yarn**)
- `backend/` — Python + FastAPI (managed with **uv**)

This is an early scaffold. It exposes a health check and a food-photo analysis endpoint that
uses a LangChain Gemini vision agent and the USDA FoodData Central API (no persistence yet).

## Prerequisites

- Node.js 18+ and [Yarn 1.x](https://classic.yarnpkg.com/)
- Python 3.11+ and [uv](https://docs.astral.sh/uv/)

Do **not** use `npm` or `pip` in this project.

## Setup

### 1. Environment variables

Each app reads its own env file. Copy the examples and adjust values as needed:

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

Both `.env` files are gitignored and must never be committed.

| File            | Variable        | Description                                                       |
| --------------- | --------------- | ----------------------------------------------------------------- |
| `backend/.env`  | `APP_NAME`      | Service name reported by `/health`                                |
| `backend/.env`  | `API_HOST`      | Bind host for the API server                                      |
| `backend/.env`  | `API_PORT`      | Bind port for the API server                                      |
| `backend/.env`  | `CORS_ORIGINS`  | Comma-separated allowed CORS origins                              |
| `backend/.env`  | `GEMINI_MODEL`  | Gemini model for the vision agent (default `gemini-2.5-flash`)    |
| `backend/.env`  | `GOOGLE_API_KEY`| Google AI Studio API key for the vision agent                     |
| `backend/.env`  | `USDA_API_KEY`  | USDA FoodData Central API key                                     |
| `backend/.env`  | `USDA_BASE_URL` | USDA FoodData Central base URL (default `https://api.nal.usda.gov/fdc/v1`) |
| `backend/.env`  | `MATCH_MIN_SCORE` | USDA candidate match threshold (default `1.5`)                  |
| `backend/.env`  | `MATCH_AMBIGUOUS_MARGIN` | Minimum score lead over the runner-up (default `0.25`)   |
| `frontend/.env` | `VITE_API_URL`  | Base URL of the backend API                                       |

Backend settings load from `backend/.env` via `backend/app/config.py` (pydantic-settings).
The frontend loads `frontend/.env` through Vite; only `VITE_`-prefixed variables are exposed
to the browser, so **never** place `GOOGLE_API_KEY`, `USDA_API_KEY`, or any other backend
secret in `frontend/.env`.

Get a free USDA key at <https://fdc.nal.usda.gov/api-key-signup.html> and a Google AI Studio
key at <https://ai.google.dev/gemini-api/docs/api-key>.

The configured `GEMINI_MODEL` must support image input, tool calling, and structured output.
`gemini-2.5-flash` supports all three.

### 2. Backend

```bash
cd backend
uv sync                      # create venv + install deps
uv run uvicorn app.main:app --reload
```

Health check: `GET http://localhost:8000/health` → `{"status": "ok", ...}`

Run the backend tests:

```bash
uv run pytest
```

### 3. Frontend

```bash
cd frontend
yarn install
yarn dev
```

App runs at http://localhost:5173: upload a JPEG, PNG, or WebP image (max 10 MB), preview it,
and send it to the backend for analysis. On success the app navigates to `/results`, which reads
the analysis (and the original photo preview) from `sessionStorage`, so a refresh keeps the
results. Visiting `/results` with no stored analysis redirects back to the upload page; a Back
button on the results page returns without re-running the analysis.

On `/results` each ingredient can be edited (weight in grams) or removed. Calories and macros are
recalculated deterministically in the browser from the original `nutrition_per_100g` values and
the edited weights (no Gemini or USDA calls), with dish and overall totals updating immediately.
Edits are persisted in `sessionStorage` (a refresh keeps them) and a "Reset changes" action
restores the original analysis.

Every analysis is also saved to a local **History** (`/history`) backed by IndexedDB — no backend
database or API. Each entry stores the original analysis, the current (edited) values, the photo,
and timestamps; editing an ingredient updates both `sessionStorage` and its history entry. The
History page shows image-based cards grouped into Today, Yesterday, Previous 7 days, and Older,
with per-entry delete and "Clear history" (both confirmed). Opening an entry loads it into
`/results` without overwriting any other saved analysis. History is trimmed automatically:
entries older than **3 days** are removed, and at most **15** analyses are kept (oldest first) —
enforced on app start and before each new save. Each record owns its photo, so removing a record
also removes its image.

## API

| Method | Path              | Description                                              |
| ------ | ----------------- | -------------------------------------------------------- |
| GET    | `/health`         | Liveness check                                           |
| POST   | `/api/v1/analyze` | Multipart `file` upload; returns a nutrition analysis    |

`POST /api/v1/analyze` accepts `multipart/form-data` with a single `file` field. Allowed types
are JPEG, PNG, and WebP up to 10 MB. Uploaded images are **not** persisted.

### How analysis works

1. A LangChain agent (`langchain.agents.create_agent`) backed by `ChatGoogleGenerativeAI`
   receives the image as multimodal input and returns structured output: whether the image is a
   food image, a rejection reason when it is not, and the dishes, ingredients, preparation state,
   estimated weights, and separate identification/portion confidences.
2. The backend validates `is_food_image` immediately after the vision agent. When the image
   contains no identifiable food (an animal, person, vehicle, building, landscape, empty or
   unrelated image, or any non-food object), analysis stops before any USDA work and returns a
   clear rejection reason. Raw meat is accepted; a living animal is not. Visible people or other
   objects in the background do not reject an otherwise valid food image.
3. The **backend** retrieves USDA candidates for each ingredient deterministically
   (`app/services/matching.py`):
   - rule-based alternative queries are generated (name, state-qualified forms such as
     `cooked pasta` / `pasta cooked`, synonyms, reversed word order, fallbacks), and the
     results are merged and deduplicated by FDC ID;
   - the name is normalized (lowercased, punctuation stripped, aliases expanded such as
     `mayo` → `mayonnaise`) while the original name is preserved in the response;
   - candidates are scored by name relevance, food type, preparation state, form, specificity
     and an unrelated-food penalty (hierarchy-aware, so `fish` is not penalized for `salmon`).
4. A **single LLM structured call per dish** (`app/services/selection.py`, `ChatGoogleGenerativeAI`)
   receives the dish name plus every ingredient (original name, food state, estimated weight)
   and its candidates (FDC ID, description, data type, nutrition per 100 g). It selects **only
   from the supplied candidates**, or returns `null` when none is suitable. Every selected FDC
   ID is validated against the real candidate pool in Python; invalid IDs are ignored.
5. The backend then multiplies the USDA per-100 g values by each ingredient's estimated weight
   and sums dish and overall totals. **All calorie and macro arithmetic is done in Python,
   deterministically** — the model never produces nutrition numbers.

If the LLM selection stage fails, the deterministic matcher decides instead (the safe fallback).
A `null` selection is not forced into a match: the ingredient is reported as `ambiguous` when
candidates are near-tied, otherwise `unmatched`.

Notes on the data:
- Each ingredient carries `food_state` (`raw`, `cooked`, `dried`, `canned`, or `unknown`) and
  two independent confidences: `identification_confidence` (what the food is) and
  `portion_confidence` (how sure the weight estimate is). `confidence` is retained as a
  deprecated alias of `identification_confidence` for API compatibility.
- `match_status` is `matched`, `unmatched`, or `ambiguous`. Only `matched` sets `matched_fdc_id`
  / `matched_description`; `ambiguous` means several USDA entries fit too closely to choose.
- `nutrition_source` records where the values came from (`USDA FoodData Central (<data type>)`).
- Nutrition is reported **only** when USDA provides a complete set of usable values. When an
  ingredient has no nutrition (unmatched, ambiguous, or matched-but-incomplete), `nutrition` is
  `null` and the ingredient is excluded from the totals. USDA values that are negative or
  non-finite (e.g. a negative "Carbohydrate, by difference") are treated as unavailable — never
  clamped to zero — and their original nutrient id/name/value is logged for tracing.
- A dish with any ingredient lacking nutrition is marked `is_partial: true` and lists those
  names in `missing_ingredients`; the top-level result is likewise `is_partial` with an
  aggregated `missing_ingredients`. **Partial totals are never presented as complete.**

The response looks like:

```json
{
  "filename": "meal.jpg",
  "content_type": "image/jpeg",
  "dishes": [
    {
      "name": "Chicken salad",
      "ingredients": [
        {
          "name": "chicken breast",
          "food_state": "cooked",
          "estimated_weight_g": 150,
          "identification_confidence": 0.95,
          "portion_confidence": 0.4,
          "confidence": 0.95,
          "match_status": "matched",
          "matched_fdc_id": 171477,
          "matched_description": "Chicken, broilers or fryers, breast, meat only, cooked, roasted",
          "nutrition_source": "USDA FoodData Central (SR Legacy)",
          "nutrition_per_100g": { "calories": 165, "protein_g": 31, "carbs_g": 0, "fat_g": 3.6 },
          "nutrition": { "calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4 }
        },
        {
          "name": "lettuce",
          "food_state": "raw",
          "estimated_weight_g": 50,
          "identification_confidence": 0.7,
          "portion_confidence": 0.25,
          "confidence": 0.7,
          "match_status": "unmatched",
          "matched_fdc_id": null,
          "matched_description": null,
          "nutrition_source": null,
          "nutrition_per_100g": null,
          "nutrition": null
        }
      ],
      "nutrition": { "calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4 },
      "is_partial": true,
      "missing_ingredients": ["lettuce"]
    }
  ],
  "nutrition": { "calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4 },
  "is_partial": true,
  "missing_ingredients": ["lettuce"]
}
```

Errors: `415` unsupported type or content mismatch, `413` too large, `400` empty file,
`422` missing file or no identifiable food, `502` agent/model failure or invalid output,
`503` missing configuration.

## Development commands

| Task              | Backend                              | Frontend        |
| ----------------- | ------------------------------------ | --------------- |
| Install deps      | `uv sync`                            | `yarn install`  |
| Run dev server    | `uv run uvicorn app.main:app --reload` | `yarn dev`    |
| Lint / typecheck  | `uv run ruff check .`                | `yarn lint`     |
| Test              | `uv run pytest`                      | —               |
| Build             | —                                    | `yarn build`    |
| Preview build     | —                                    | `yarn preview`  |

## Project layout

```
.
├── .gitignore
├── AGENTS.md           # conventions for contributors and agents
├── backend/            # FastAPI service (uv)
│   ├── .env.example    # backend env template
│   ├── .env            # backend local values (gitignored)
│   ├── app/
│   │   ├── config.py       # settings loaded from backend/.env
│   │   ├── dependencies.py # builds the shared analyzer (agent + USDA client)
│   │   ├── main.py         # app + /health endpoint
│   │   ├── schemas.py      # Pydantic models (dishes, ingredients, nutrition)
│   │   ├── routers/        # API route modules (/api/v1/analyze)
│   │   └── services/       # LangChain agent, USDA client + matcher, deterministic analysis
│   ├── tests/          # pytest suite (agent, USDA, and matching mocked)
│   └── pyproject.toml
└── frontend/           # React + TS + Vite (Yarn)
    ├── .env.example    # frontend env template
    ├── .env            # frontend local values (gitignored)
    ├── src/
    │   ├── api.ts      # API client + shared types
    │   └── App.tsx     # upload + preview + result UI
    └── package.json
```

## Security notes

- Never commit `.env` or any real secrets.
- `.env.example` files contain placeholders only.
- Backend secrets must never be exposed through `VITE_*` variables.
