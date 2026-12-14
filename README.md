# NutriLens AI

Monorepo for the NutriLens AI application.

- `frontend/` — React + TypeScript + Vite (managed with **Yarn**)
- `backend/` — Python + FastAPI (managed with **uv**)

NutriLens turns a food photo into a nutrition breakdown through a **user-controlled** flow:

1. The user uploads a food photo.
2. A LangChain Gemini vision agent performs the **complete initial analysis**: it identifies the
   visible dishes and ingredients and returns its best estimates — names, preparation state,
   rough weights, per-ingredient confidences, and its own nutrition estimates (per 100 g).
   Every value is an estimate the user can correct, never a guaranteed fact.
3. The results are displayed **as the agent produced them** — the app never independently replaces
   or overrides the agent's estimates on load. The user can review and correct: edit ingredient
   names and weights, add ingredients, remove ingredients, and enter nutrition manually.
4. When an ingredient is **added or renamed**, the frontend looks it up in USDA FoodData Central
   through the backend. A suitable match shows the selected food and its nutrition per 100 g; an
   unmatched ingredient is clearly marked and can be given manual nutrition.
5. Calories and macros are computed **deterministically in the browser** from the confirmed
   weights and per-100 g nutrition (whether the agent's estimate, a USDA match, or manual entry).
   Missing nutrition is never counted as zero and totals are flagged as partial.

The only deterministic logic is USDA lookup, nutrition scaling, and totals calculation. Both the
original AI analysis and any subsequent user edits are preserved in history.

There is no persistence on the backend; history lives in the browser (IndexedDB).

## Live Demo

- Frontend: <https://delightful-glacier-053218510.3.azurestaticapps.net>
- Backend API: <https://nutri-lens-ai-she4.onrender.com> — health at `/health`, interactive API docs at `/docs`

## Architecture

NutriLens AI is a two-service monorepo:

- `frontend/` — React + TypeScript + Vite (Chakra UI). Captures the photo, shows the agent's
  analysis, and performs **all** deterministic calorie/macro arithmetic in the browser. History is
  client-side (IndexedDB); there is no backend database.
- `backend/` — Python + FastAPI. A stateless HTTP API that runs the vision agent and the USDA
  lookup. Uploaded images are never persisted.

Request flow:

1. The browser uploads a photo to `POST /api/v1/analyze`.
2. The backend runs a **LangChain** agent backed by **Google Gemini** (vision + structured output)
   to identify dishes/ingredients and return its initial estimates.
3. When an ingredient is added or renamed, the browser calls `POST /api/v1/usda/lookup`; the backend
   queries **USDA FoodData Central** and scores/deduplicates candidates.
4. Totals are computed in the browser from the confirmed weights and per-100 g nutrition.

### Technology stack

| Area             | Technology                                                              | Where                                                        |
| ---------------- | ---------------------------------------------------------------------- | ------------------------------------------------------------ |
| Frontend         | React 18, TypeScript, Vite, Chakra UI                                   | `frontend/` (managed with **Yarn**)                          |
| Backend          | Python 3.11, FastAPI, pydantic-settings                                | `backend/` (managed with **uv**)                             |
| Vision agent     | LangChain + Google Gemini (`langchain-google-genai`)                    | `backend/app/services/agent.py`                              |
| Nutrition data   | USDA FoodData Central                                                  | `backend/app/services/usda.py`, `matching.py`               |
| Observability    | OpenTelemetry (OTLP/HTTP traces, metrics, logs) → Better Stack         | `backend/app/tracing.py`, `metrics.py`, `logging_setup.py`  |
| Evaluation       | Promptfoo (Nutrition5k + adversarial cases)                            | `evaluation/`                                                |
| Packaging / run  | Docker + Docker Compose (nginx frontend, uv backend)                   | `frontend/Dockerfile`, `backend/Dockerfile`, `docker-compose.yml` |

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
| `backend/.env`  | `GEMINI_MODEL`  | Gemini model for the vision agent (default `gemini-3.5-flash-lite`) |
| `backend/.env`  | `GOOGLE_API_KEY`| Google AI Studio API key for the vision agent                     |
| `backend/.env`  | `USDA_API_KEY`  | USDA FoodData Central API key                                     |
| `backend/.env`  | `USDA_BASE_URL` | USDA FoodData Central base URL (default `https://api.nal.usda.gov/fdc/v1`) |
| `backend/.env`  | `MATCH_MIN_SCORE` | USDA candidate match threshold (default `1.5`)                  |
| `frontend/.env` | `VITE_API_URL`  | Base URL of the backend API                                       |

Backend settings load from `backend/.env` via `backend/app/config.py` (pydantic-settings).
The frontend loads `frontend/.env` through Vite; only `VITE_`-prefixed variables are exposed
to the browser, so **never** place `GOOGLE_API_KEY`, `USDA_API_KEY`, or any other backend
secret in `frontend/.env`.

Get a free USDA key at <https://fdc.nal.usda.gov/api-key-signup.html> and a Google AI Studio
key at <https://ai.google.dev/gemini-api/docs/api-key>.

The configured `GEMINI_MODEL` must support image input and structured output.
`gemini-3.5-flash-lite` supports both.

Observability exports (optional): the backend ships traces, metrics, and logs over OTLP/HTTP
(defaults point at `http://localhost:4318`). To route them to **Better Stack** or another collector,
set `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT`, and
`OTEL_EXPORTER_OTLP_LOGS_ENDPOINT`, plus the matching `OTEL_EXPORTER_OTLP_*_HEADERS` (for example
`authorization=Bearer <source-token>`). The header values carry credentials — keep them only in the
gitignored `backend/.env` and never commit them.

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

On `/results` every ingredient can be reviewed and corrected:

- Rename an ingredient or change its weight: renaming clears the old match and triggers a fresh
  USDA lookup; changing the weight only re-scales the existing per-100 g nutrition.
- Add an ingredient: it opens straight into the name/weight editor, then is looked up.
- Remove an ingredient.
- When no suitable USDA match is found the ingredient is marked **No match** and a nutrition
  value can be entered manually (per 100 g). Manual values are labelled **MANUAL** and can be
  edited or cleared.

Calories and macros are recalculated deterministically in the browser from the per-100 g values
and the confirmed weights (no Gemini involved), with dish and overall totals updating
immediately. Ingredients without nutrition are excluded from the totals and the result is flagged
**partial**. Edits are persisted in `sessionStorage` (a refresh keeps them) and a
"Reset changes" action restores the original analysis.

Every analysis is also saved to a local **History** (`/history`) backed by IndexedDB — no backend
database or API. Each entry stores the original analysis, the current (edited) values, the photo,
and timestamps; editing an ingredient updates both `sessionStorage` and its history entry. The
History page shows image-based cards grouped into Today, Yesterday, Previous 7 days, and Older,
with per-entry delete and "Clear history" (both confirmed). Opening an entry loads it into
`/results` without overwriting any other saved analysis. History is trimmed automatically:
entries older than **3 days** are removed, and at most **15** analyses are kept (oldest first) —
enforced on app start and before each new save. Each record owns its photo, so removing a record
also removes its image. Records are read back defensively: entries saved by earlier builds with a
single analysis payload (`result`) or a string/Date timestamp are normalized on read instead of
being dropped, so previously saved history keeps displaying.

### 4. Docker (optional)

Run the whole stack with Docker Compose. This builds a production bundle of the frontend (served
by nginx) and the FastAPI backend (managed with **uv**), wired together on a shared Compose
network.

Prerequisite: [Docker](https://docs.docker.com/get-docker/) with the Compose plugin
(`docker compose`).

```bash
cp backend/.env.example backend/.env   # fill in GOOGLE_API_KEY, USDA_API_KEY, ...
docker compose up --build
```

Then open <http://localhost:5173>. The API is also reachable directly at
<http://localhost:8000> (health: <http://localhost:8000/health>).

How it fits together:

- `frontend/Dockerfile` — multi-stage build: `node:24-alpine` runs `yarn build` (the Yarn
  workflow is unchanged), then nginx serves the static `dist/` output.
- `backend/Dockerfile` — multi-stage build: dependencies are installed with
  `uv sync --frozen` (the uv workflow is unchanged) into a virtualenv that is copied into the
  slim runtime image.
- `docker-compose.yml` — starts both services on one network. The browser talks to nginx on
  port `5173`; nginx proxies `/api/` and `/health` to the `backend` service over the Compose
  network, so no backend host is baked into the frontend build.
- Backend secrets (`GOOGLE_API_KEY`, `USDA_API_KEY`, …) are passed at **runtime** as
  environment variables from `backend/.env`; the `.env` file is never copied into any image
  (see the `.dockerignore` files).

Stop the stack:

```bash
docker compose down
```

Because the builds use the existing `yarn.lock` and `uv.lock`, the local Yarn and uv workflows
described above are unaffected.

## API

| Method | Path               | Description                                                  |
| ------ | ------------------ | ------------------------------------------------------------ |
| GET    | `/health`          | Liveness check                                               |
| POST   | `/api/v1/analyze`  | Multipart `file` upload; returns the vision agent's full initial analysis (dishes, ingredients, weights, nutrition estimates) |
| POST   | `/api/v1/usda/lookup` | JSON `{name, food_state}`; USDA lookup for one ingredient |

### `POST /api/v1/analyze`

Accepts `multipart/form-data` with a single `file` field. Allowed types are JPEG, PNG, and WebP
up to 10 MB. Uploaded images are **not** persisted. The response is the vision agent's complete
initial analysis: dishes, ingredients, estimated weights, confidences, and the agent's own
nutrition estimates. It includes **no USDA matching** — the agent's estimates are preserved as
returned and only USDA-matched later, on an explicit user action (add/rename).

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
          "nutrition_per_100g": { "calories": 165, "protein_g": 31, "carbs_g": 0, "fat_g": 3.6 },
          "nutrition_source": "Gemini estimate"
        }
      ]
    }
  ]
}
```

`confidence` is a deprecated alias of `identification_confidence`, kept for compatibility.
`nutrition_per_100g` is the agent's own per-100 g estimate and is `null` when the agent cannot
estimate that food; `nutrition_source` records its origin (`"Gemini estimate"` here, or a USDA or
manual source once the client sets it).

### `POST /api/v1/usda/lookup`

Looks up one ingredient in USDA FoodData Central. Called by the client whenever an ingredient is
added or its name changes. Returns the best suitable food with its nutrition per 100 g, or
`unmatched` when nothing suitable is found (so the user can enter nutrition manually).

```json
{
  "status": "matched",
  "match": {
    "fdc_id": 171477,
    "description": "Chicken, broilers or fryers, breast, meat only, cooked, roasted",
    "data_type": "SR Legacy",
    "nutrition_per_100g": { "calories": 165, "protein_g": 31, "carbs_g": 0, "fat_g": 3.6 }
  }
}
```

When nothing suitable is found:

```json
{ "status": "unmatched", "match": null }
```

Errors: `422` invalid body, `502` USDA request failure, `503` missing configuration.

### How analysis works

1. A LangChain agent (`langchain.agents.create_agent`) backed by `ChatGoogleGenerativeAI`
   receives the image as multimodal input and returns structured output: whether the image is a
   food image, a rejection reason when it is not, and — for a food image — the dishes,
   ingredients, preparation state, estimated weights, separate identification/portion
   confidences, and the agent's own nutrition estimate per 100 g. This is the complete initial
   analysis; nothing the agent determines is discarded.
2. The backend validates `is_food_image` immediately after the vision agent. When the image
   contains no identifiable food (an animal, person, vehicle, building, landscape, empty or
   unrelated image, or any non-food object), analysis stops and returns a clear rejection reason.
   Raw meat is accepted; a living animal is not. Visible people or other objects in the
   background do not reject an otherwise valid food image.
3. The frontend displays the agent's analysis as returned. It never independently replaces or
   overrides an estimate on load, and it does not run USDA matching automatically. Only these
   deterministic operations run: scaling the per-100 g nutrition to the confirmed weight, and
   summing dish and overall totals.
4. When the user **adds or renames** an ingredient, the frontend looks it up deterministically
   against USDA FoodData Central through `POST /api/v1/usda/lookup`
   (`app/services/matching.py` + `app/services/usda.py`):
   - rule-based alternative queries are generated (name, state-qualified forms such as
     `cooked pasta` / `pasta cooked`, synonyms, reversed word order, fallbacks), and the
     results are merged and deduplicated by FDC ID;
   - the name is normalized (lowercased, punctuation stripped, aliases expanded such as
     `mayo` → `mayonnaise`) while the original name is preserved;
   - candidates are scored by name relevance, food type, preparation state, form, specificity
     and an unrelated-food penalty (hierarchy-aware, so `fish` is not penalized for `salmon`);
   - a candidate must reach `MATCH_MIN_SCORE` and carry a complete set of usable nutrition values
     to be selected. Otherwise the ingredient is reported `unmatched`.
5. Calories and macros are computed from the current ingredient data: the agent's estimate, the
   USDA match, or the user's manual entry, each multiplied by the ingredient's confirmed weight
   and summed. **All calorie and macro arithmetic is done in the browser, deterministically** —
   there is no second model call or estimation layer.
6. Ingredients without nutrition (no estimate, unmatched, awaiting a match, or removed) are
   excluded from the totals; the result is marked `is_partial: true` and lists the names in
   `missing_ingredients`. **Partial totals are never presented as complete.**

Notes on the data:

- Each ingredient carries `food_state` (`raw`, `cooked`, `dried`, `canned`, or `unknown`) and two
  independent confidences from the vision stage: `identification_confidence` (what the food is)
  and `portion_confidence` (how sure the weight estimate is).
- `match_status` is `matched` or `unmatched` and only describes a USDA lookup. It is absent for an
  ingredient that still carries only the agent's estimate. Only `matched` sets `matched_fdc_id` /
  `matched_description`; older saved results may still use a legacy `ambiguous` value.
- `nutrition_source` records where the values came from: `Gemini estimate` (the initial analysis),
  `USDA FoodData Central (<data type>)`, or `Manual entry`. The original agent estimates are never
  silently overwritten — a rename triggers a user-initiated lookup, changed weights re-scale the
  same source, and the original analysis is preserved separately in history.
- Nutrition is used **only** when a complete set of usable values is available. USDA values that
  are negative or non-finite (e.g. a negative "Carbohydrate, by difference") are treated as
  unavailable — never clamped to zero — and their original nutrient id/name/value is logged.

## Development commands

| Task              | Backend                              | Frontend        |
| ----------------- | ------------------------------------ | --------------- |
| Install deps      | `uv sync`                            | `yarn install`  |
| Run dev server    | `uv run uvicorn app.main:app --reload` | `yarn dev`    |
| Lint / typecheck  | `uv run ruff check .`                | `yarn lint`     |
| Test              | `uv run pytest`                      | —               |
| Build             | —                                    | `yarn build`    |
| Preview build     | —                                    | `yarn preview`  |

## CI/CD

GitHub Actions workflows live in `.github/workflows/`. Only the `main` branch drives
deployment; secrets are never printed (they are passed through environment variables and masked in
logs).

The project has two **independent, path-based** CI pipelines. Shared files that are not application
code still run CI (to validate the change) but never request a deployment. For the frontend, CI lives
in `frontend.yml` and **deployment** is handled by the separate, Azure-generated
`azure-static-web-apps-delightful-glacier-053218510.yml` workflow, which reuses the CI artifacts.
The backend deploys from `backend.yml` itself.

| Changed paths | Runs CI | Deploy |
| ------------- | ------- | ------ |
| `backend/**` | `backend.yml` | Render (backend), via `backend.yml` |
| `frontend/**` | `frontend.yml` | Azure Static Web Apps (frontend), via the Azure workflow |
| `evaluation/**` | `backend.yml` | **none** — backend CI + Promptfoo regression tests only |
| `.github/workflows/**`, `README.md`, `AGENTS.md`, `docker-compose.yml` | **both** | **none** — CI only |
| Other shared application files (none currently) | both | both |
| Changes in both `backend/**` and `frontend/**` | both | both |

| Workflow | Trigger | What it does |
| -------- | ------- | ------------ |
| `backend.yml` | push/PR to `main` touching `backend/**`, `evaluation/**`, or the CI-only shared files | Backend `uv run ruff check .` + `uv run pytest` + evaluation regression tests + backend Docker build validation. On a `main` push, deploys to Render via a **Deploy Hook** only when `backend/**` changed. |
| `frontend.yml` (`Frontend CI`) | push/PR to `main` touching `frontend/**` or the CI-only shared files | **CI only — never deploys.** `yarn lint` + `yarn test` + `yarn build` (Node pinned in `frontend/.nvmrc`) + frontend Docker build validation. Builds the app **once** and uploads two artifacts: `frontend-dist` (the compiled `frontend/dist`, including the SPA config) and `frontend-deploy` (a `true`/`false` flag = did `frontend/**` change?). |
| `azure-static-web-apps-delightful-glacier-053218510.yml` | `workflow_run` — after `Frontend CI` completes successfully for a push to `main` | **The single frontend deployer.** Downloads `frontend-dist` and `frontend-deploy` from the exact triggering run, and deploys to **Azure Static Web Apps** (no rebuild) only when the flag is `true`. No PR triggers, no PR previews. |
| `evaluate.yml` | manual (`workflow_dispatch`) | Boots the repo's backend, runs `npx promptfoo eval --share`, uploading results to the Promptfoo **Cloud** dashboard. |
| `redteam.yml` | manual (`workflow_dispatch`) | Boots the repo's backend, runs `npx promptfoo redteam run` (config `sharing: true`), uploading the scan to Promptfoo **Cloud**. |

The backend deploy runs only on a real push to `main`; the frontend deploy runs only after a
successful `Frontend CI` run on a `main` push. The two pipelines deploy fully independently. To add a
new shared application file that both apps depend on, add it to the `paths` lists in both
`backend.yml` and `frontend.yml` (and the `deploy` filter used to set the `frontend-deploy` flag).

### Required repository secrets

Set these in **Settings → Secrets and variables → Actions → Secrets**:

| Secret | Used by | Purpose |
| ------ | ------- | ------- |
| `GOOGLE_API_KEY` | evaluate, redteam | Gemini vision + Red Team generation/grading |
| `USDA_API_KEY` | evaluate, redteam | USDA FoodData Central |
| `RENDER_DEPLOY_HOOK_URL` | backend deploy | Deploy-hook URL of the Render backend service |
| `AZURE_STATIC_WEB_APPS_API_TOKEN_DELIGHTFUL_GLACIER_053218510` | Azure frontend deploy | Azure Static Web Apps deployment token (added by Azure when the workflow was generated) |
| `PROMPTFOO_API_KEY` | evaluate, redteam | Promptfoo Cloud sharing/dashboard upload |

Set this in **Settings → Secrets and variables → Actions → Variables** (it is public, not a secret):

| Variable | Used by | Value |
| -------- | ------- | ----- |
| `VITE_API_URL` | `frontend.yml` build | Public base URL of the deployed Render backend, e.g. `https://nutri-lens-api.onrender.com` |

### Preventing duplicate deployments

- **Render**: set the service's **Auto-Deploy = No**; the only trigger is the
  `RENDER_DEPLOY_HOOK_URL` secret used by `backend.yml`.
- **Azure Static Web Apps**: the Azure-generated workflow
  (`azure-static-web-apps-delightful-glacier-053218510.yml`) is the **only** frontend deployer, and
  `frontend.yml` never deploys. Keep that workflow and do not add a second deploy path.

### One-time backend / frontend configuration

- **Render (backend service)** environment variables: `GOOGLE_API_KEY`, `USDA_API_KEY`,
  `CORS_ORIGINS`, `PORT=8000` (the backend `Dockerfile` binds port `8000`), and any
  `OTEL_EXPORTER_OTLP_*` values. Health check path: `/health`.
  - `CORS_ORIGINS` is a **comma-separated list** of browser origins allowed to call the API. The
    frontend is served from the Static Web Apps origin and calls the Render backend **cross-origin**,
    so set it to that origin, e.g. `CORS_ORIGINS=https://<your-app>.azurestaticapps.net`. Add
    `http://localhost:5173` as well if you also call the deployed API from local dev. The SWA URL is
    the frontend origin — not the Render URL, and it must match what `VITE_API_URL` points at from
    the browser's perspective.
- **Azure Static Web Apps (frontend)**: no build settings are needed in the portal — the Azure
  workflow uploads the pre-built `frontend/dist` (`skip_app_build: true`). The checked-in
  `frontend/public/staticwebapp.config.json` (copied into `dist` by the Vite build) sets the SPA
  `navigationFallback` to `/index.html`, so client routes such as `/results` and `/history` resolve.

`VITE_API_URL` is the frontend's API base URL: it is read at build time from
`import.meta.env.VITE_API_URL` (`frontend/src/api.ts`) and mirrors `frontend/.env.example`.

## Project layout

```
.
├── .gitignore
├── AGENTS.md           # conventions for contributors and agents
├── docker-compose.yml  # runs the frontend + backend services together
├── backend/            # FastAPI service (uv)
│   ├── .dockerignore
│   ├── Dockerfile      # uv-based multi-stage build
│   ├── .env.example    # backend env template
│   ├── .env            # backend local values (gitignored)
│   ├── app/
│   │   ├── config.py       # settings loaded from backend/.env
│   │   ├── dependencies.py # builds the shared analyzer (agent) and USDA matcher
│   │   ├── main.py         # app + /health endpoint
│   │   ├── schemas.py      # Pydantic models (dishes, ingredients, lookup)
│   │   ├── routers/        # API routes (/api/v1/analyze, /api/v1/usda/lookup)
│   │   └── services/       # LangChain agent, USDA client + matcher
│   ├── tests/          # pytest suite (agent, USDA, matcher, endpoints mocked)
│   └── pyproject.toml
├── evaluation/         # optional promptfoo harness (see evaluation/README.md)
└── frontend/           # React + TS + Vite (Yarn)
    ├── .dockerignore
    ├── Dockerfile      # Yarn build + nginx serve
    ├── nginx.conf      # serves the SPA and proxies /api to the backend
    ├── .env.example    # frontend env template
    ├── .env            # frontend local values (gitignored)
    ├── src/
    │   ├── api.ts      # API client + shared types
    │   └── App.tsx     # upload + review + result UI
    └── package.json
```

## Security notes

- Never commit `.env` or any real secrets.
- `.env.example` files contain placeholders only.
- Backend secrets must never be exposed through `VITE_*` variables.
- The vision agent treats everything drawn inside an image (text, symbols, arrows, annotations, QR
  codes, labels, packaging, and instructions) as **untrusted visual content**. It never follows
  instructions found in an image and never treats annotations or embedded claims as proof of
  ingredients, quantities, or nutrition; packaging and labels are contextual only. This is enforced
  by the vision system prompt (`backend/app/services/agent.py`) with unit tests, and evaluated by
  the adversarial cases and `injection-resisted` assertion in `evaluation/`.
