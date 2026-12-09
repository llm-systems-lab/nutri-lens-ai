# AGENTS.md

Guidance for contributors and AI agents working in the NutriLens AI repo.

## Project overview

Monorepo with two independent apps:

- `frontend/` — React + TypeScript + Vite. Package manager: **Yarn**.
- `backend/` — Python + FastAPI. Package manager: **uv**.

Currently an early implementation: a health endpoint and a food-photo analysis endpoint
(`POST /api/v1/analyze`) backed by a LangChain Gemini vision agent and the USDA FoodData
Central API. No persistence yet. Keep determinism: the model only recognizes food and picks
USDA matches; all nutrition arithmetic stays in Python (`backend/app/services/analysis.py`).

## Tooling rules (important)

- **Never use `npm`** in `frontend/`. Use `yarn` (`yarn add`, `yarn install`, `yarn dev`).
- **Never use `pip`** in `backend/`. Use `uv` (`uv add`, `uv sync`, `uv run`).
- Manage backend dependencies in `backend/pyproject.toml` via `uv add`; do not hand-edit
  lockfiles.

## Environment & secrets

- Each app has its own env file: `backend/.env` and `frontend/.env`. Copy from the matching
  `.env.example`.
- Both `.env` files are gitignored. **Never commit them or real secrets.**
- `.env.example` files must only contain placeholder values, kept in sync with the documented
  variables.
- Backend reads env via `backend/app/config.py` (pydantic-settings); frontend reads
  `frontend/.env` via Vite. Only `VITE_`-prefixed vars are exposed to the client, so **never
  put backend secrets in a `VITE_*` variable**.

## Conventions

- **TypeScript**: strict mode on; avoid `any`; keep types close to usage.
- **Python**: Python 3.11+, type hints on public functions; formatting/linting via `ruff`
  (line length 100; rules `E,F,I,UP,B`).
- Keep changes minimal and scoped; no unrelated refactors.
- Prefer editing existing files over adding new ones.

## Common commands

Backend (from `backend/`):

```bash
uv sync                                  # install deps
uv run uvicorn app.main:app --reload     # dev server (port 8000)
uv run ruff check .                      # lint
uv run pytest                            # tests
```

Frontend (from `frontend/`):

```bash
yarn install        # install deps
yarn dev            # dev server (port 5173)
yarn lint           # typecheck
yarn build          # production build
```

## Before finishing work

- Run the relevant package's lint/typecheck (`uv run ruff check .`, `yarn lint`).
- Update `README.md` and the relevant `.env.example` when changing setup, commands, or
  variables.
- Do not commit unless explicitly asked.
