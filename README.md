# NutriLens AI

Monorepo for the NutriLens AI application.

- `frontend/` — React + TypeScript + Vite (managed with **Yarn**)
- `backend/` — Python + FastAPI (managed with **uv**)

This is an initial scaffold: it contains only a health check and no business logic.

## Prerequisites

- Node.js 18+ and [Yarn 1.x](https://classic.yarnpkg.com/)
- Python 3.11+ and [uv](https://docs.astral.sh/uv/)

Do **not** use `npm` or `pip` in this project.

## Setup

### 1. Environment variables

Copy the example file and adjust values as needed:

```bash
cp .env.example .env
```

`.env` is gitignored and must never be committed. Both apps read from this single root file
(the backend via `backend/app/config.py`, the frontend via Vite's `envDir`).

| Variable       | Used by  | Description                        |
| -------------- | -------- | ---------------------------------- |
| `APP_NAME`     | backend  | Service name reported by `/health` |
| `API_HOST`     | backend  | Bind host for the API server       |
| `API_PORT`     | backend  | Bind port for the API server       |
| `VITE_API_URL` | frontend | Base URL of the backend API        |

### 2. Backend

```bash
cd backend
uv sync                      # create venv + install deps
uv run uvicorn app.main:app --reload
```

Health check: `GET http://localhost:8000/health` → `{"status": "ok", ...}`

### 3. Frontend

```bash
cd frontend
yarn install
yarn dev
```

App runs at http://localhost:5173 and calls the backend health endpoint.

## Development commands

| Task              | Backend                              | Frontend        |
| ----------------- | ------------------------------------ | --------------- |
| Install deps      | `uv sync`                            | `yarn install`  |
| Run dev server    | `uv run uvicorn app.main:app --reload` | `yarn dev`    |
| Lint / typecheck  | `uv run ruff check .`                | `yarn lint`     |
| Build             | —                                    | `yarn build`    |
| Preview build     | —                                    | `yarn preview`  |

## Project layout

```
.
├── .env.example        # template for environment variables
├── .env                # local values (gitignored)
├── .gitignore
├── AGENTS.md           # conventions for contributors and agents
├── backend/            # FastAPI service (uv)
│   ├── app/
│   │   ├── config.py   # settings loaded from root .env
│   │   └── main.py     # app + /health endpoint
│   └── pyproject.toml
└── frontend/           # React + TS + Vite (Yarn)
    ├── src/
    └── package.json
```

## Security notes

- Never commit `.env` or any real secrets.
- `.env.example` contains placeholders only.
