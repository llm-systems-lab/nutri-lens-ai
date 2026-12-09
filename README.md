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
and send it to the backend for analysis.

## API

| Method | Path              | Description                                              |
| ------ | ----------------- | -------------------------------------------------------- |
| GET    | `/health`         | Liveness check                                           |
| POST   | `/api/v1/analyze` | Multipart `file` upload; returns a nutrition analysis    |

`POST /api/v1/analyze` accepts `multipart/form-data` with a single `file` field. Allowed types
are JPEG, PNG, and WebP up to 10 MB. Uploaded images are **not** persisted.

### How analysis works

1. A LangChain agent (`langchain.agents.create_agent`) backed by `ChatGoogleGenerativeAI`
   receives the image as multimodal input and returns structured output: dishes, ingredients,
   estimated weights, and per-ingredient confidence.
2. For each ingredient the agent calls the `search_food_nutrition` tool, which queries the
   USDA FoodData Central API and returns matching foods with nutrition per 100 g. The agent
   records the chosen `fdc_id` on each ingredient.
3. The backend then multiplies the USDA per-100 g values by each ingredient's estimated weight
   and sums dish and overall totals. **All calorie and macro arithmetic is done in Python,
   deterministically** — the model never produces nutrition numbers.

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
          "estimated_weight_g": 150,
          "confidence": 0.9,
          "matched_fdc_id": 171477,
          "matched_description": "Chicken, broilers or fryers, breast...",
          "nutrition_per_100g": { "calories": 165, "protein_g": 31, "carbs_g": 0, "fat_g": 3.6 },
          "nutrition": { "calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4 }
        }
      ],
      "nutrition": { "calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4 }
    }
  ],
  "nutrition": { "calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4 }
}
```

Errors: `415` unsupported type or content mismatch, `413` too large, `400` empty file,
`422` missing file, `502` agent/model failure or invalid output, `503` missing configuration.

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
│   │   └── services/       # LangChain agent, USDA client, deterministic analysis
│   ├── tests/          # pytest suite (agent + USDA mocked)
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
