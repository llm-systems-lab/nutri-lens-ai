# NutriLens AI

Monorepo for the NutriLens AI application.

- `frontend/` — React + TypeScript + Vite (managed with **Yarn**)
- `backend/` — Python + FastAPI (managed with **uv**)

This is an early scaffold. It exposes a health check and a mock food-photo analysis
endpoint (no real analysis or persistence yet).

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

| File            | Variable       | Description                          |
| --------------- | -------------- | ------------------------------------ |
| `backend/.env`  | `APP_NAME`     | Service name reported by `/health`   |
| `backend/.env`  | `API_HOST`     | Bind host for the API server         |
| `backend/.env`  | `API_PORT`     | Bind port for the API server         |
| `backend/.env`  | `CORS_ORIGINS` | Comma-separated allowed CORS origins |
| `frontend/.env` | `VITE_API_URL` | Base URL of the backend API          |

Backend settings load from `backend/.env` via `backend/app/config.py` (pydantic-settings).
The frontend loads `frontend/.env` through Vite; only `VITE_`-prefixed variables are exposed
to the browser, so never place backend secrets in `frontend/.env`.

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
and send it to the backend for a mock analysis.

## API

| Method | Path             | Description                                            |
| ------ | ---------------- | ------------------------------------------------------ |
| GET    | `/health`        | Liveness check                                         |
| POST   | `/api/v1/analyze` | Multipart `file` upload; returns a mock analysis result |

`POST /api/v1/analyze` accepts `multipart/form-data` with a single `file` field. Allowed types
are JPEG, PNG, and WebP up to 10 MB. Uploaded images are **not** persisted. Errors:
`415` unsupported type, `413` too large, `400` empty file.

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
│   │   ├── config.py   # settings loaded from backend/.env
│   │   ├── main.py     # app + /health endpoint
│   │   ├── schemas.py  # Pydantic response models
│   │   └── routers/    # API route modules (/api/v1/analyze)
│   ├── tests/          # pytest suite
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
