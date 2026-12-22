# ResumAI

AI-powered resume intelligence and builder platform for analyzing, evaluating, optimizing, and tailoring resumes to specific companies, roles, and job descriptions.

## Overview

ResumAI combines resume parsing, ATS-compatibility analysis, job-description matching, and actionable recommendations. It supports guest-first analysis (no account required) and authenticated workspaces for saved history, professional profiles, and resume version management.

> **Status:** Early product. The repository currently contains the guest-first landing/auth pages, the
> resume upload frontend, and the FastAPI resume ingestion backend (PDF/DOCX validation, private
> storage, deterministic extraction, guest sessions, and authenticated history).

## Key Features (Planned / In Scope)

- **Guest resume analysis**: Upload a PDF/DOCX and get a full analysis without registration.
- **ATS & quality analysis**: Structure/readability checks, ATS parsing simulation, keyword coverage, and category-wise scoring with explanations.
- **Job-description matching**: Optional JD comparison for role-specific gap analysis and recommendations.
- **Authenticated workspaces**: Save analyses, revisit prior work, and manage resume versions per company/role.
- **Professional profile**: Centralized source of truth (experience, projects, skills, links, achievements) for resume generation.
- **AI resume copilot**: Context-aware, reviewable suggestions (no fabricated claims; user approval required before applying changes).
- **Resume version management**: Master resume + tailored versions, history preserved, compare/restore.

### Future Scope (Not in Current MVP)

- LaTeX resume compilation/editing pipeline.
- External profile integrations (GitHub/LinkedIn/LeetCode/portfolio) beyond storing URLs.

## Tech Stack & Architecture

Based on the project specification in `AGENTS.md` (no application code is committed yet):

| Layer | Planned technology |
|---|---|
| Frontend | TypeScript web app (planned: React + Vite) |
| Backend | Python API service (planned: FastAPI) |
| Data/ORM | SQLite via Supabase + SQLAlchemy |
| Migrations | Alembic |
| Schemas/Validation | Pydantic (backend), TypeScript types (frontend) |
| Auth | Supabase Auth (`auth.users`) |
| Storage | Supabase Storage (original uploads / generated PDFs; file refs in DB) |
| AI | LLM-backed contextual analysis with structured, validated outputs; deterministic scoring where appropriate |

**Architecture principles (from `AGENTS.md`):**
- Frontend, backend, database, and AI responsibilities stay separated.
- Analyze before recommending; never fabricate user credentials/experience.
- Guest analysis is ephemeral; user-owned data is protected (RLS + backend ownership checks).
- AI changes require explicit user approval; master profile is never auto-modified.

## Repository Structure

```text
.
├── .github/
│   └── workflows/
│       └── ci.yml          # CI: Frontend CI, Backend CI, Schema Validation
├── .gitignore
├── AGENTS.md               # Product/engineering rules and data model spec
├── README.md
├── requirements.txt        # Pinned backend runtime dependencies for root .venv
├── scripts/
│   ├── ensure-venv.sh      # Shared .venv bootstrap (called by run scripts)
│   ├── run-backend.sh      # FastAPI (uvicorn) on http://127.0.0.1:8000
│   ├── run-frontend.sh     # Vite dev server on http://localhost:5173
│   └── run-all.sh          # Run both together and stop both on exit
├── frontend/               # TypeScript frontend (package.json, src/, tests/)
└── backend/                # Python backend (pyproject.toml, app/, tests/)
    ├── alembic/            # Database migrations
    ├── alembic.ini
    └── app/                # API, models, schemas, services
```

## Prerequisites

- **Node.js** 22+ and a package manager (`npm`/`pnpm`/`yarn`) for the frontend.
- **Python** 3.12+ for the backend.
- **uv** (recommended) or `pip` for Python dependency management.
- A Supabase project (Auth + Storage + database) when backend integration is implemented.

## Local Setup

### 1. Clone

```bash
git clone <repository-url>
cd ResumAI
```

### 2. Environment Variables

Create local env files from examples (never commit real secrets):

```bash
# when present
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```

**Backend (`backend/.env.example` - planned):**

| Variable | Purpose |
|---|---|
| `APP_ENV` | `development` / `test` / `production` |
| `DATABASE_URL` | SQLAlchemy database URL (SQLite/Supabase connection) |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_ANON_KEY` | Supabase anon/public key (client-safe) |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key (server-only) |
| `SUPABASE_JWT_SECRET` | JWT verification secret (server-only) |
| `STORAGE_BUCKET` | Supabase Storage bucket for resumes/PDFs |
| `AI_PROVIDER_API_KEY` | LLM provider key (server-only) |

**Frontend (`frontend/.env.example` - planned):**

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Backend API base URL |
| `VITE_SUPABASE_URL` | Supabase project URL |
| `VITE_SUPABASE_ANON_KEY` | Supabase anon/public key |

Use only the variables required by the actual implementation; keep `.env.example` placeholders non-sensitive.

### 3. Run backend and frontend (scripts)

`requirements.txt` at the repository root pins the backend runtime dependencies. Every run
script (`run-backend.sh`, `run-frontend.sh`, and `run-all.sh`) invokes `scripts/ensure-venv.sh`
automatically before booting, so no separate virtualenv step is required. It creates root
`.venv` when missing, recreates incomplete virtualenvs, and re-syncs pinned dependencies whenever
`requirements.txt` changes. `frontend/node_modules` is installed on first run if missing.

```bash
# Both services together; Ctrl-C stops both
./scripts/run-all.sh

# Or run them separately
./scripts/run-backend.sh    # http://127.0.0.1:8000 (docs at /docs)
./scripts/run-frontend.sh   # http://localhost:5173
```

Optional overrides: `BACKEND_HOST` and `BACKEND_PORT` for `run-backend.sh`; extra arguments are
forwarded to uvicorn / Vite (for example `./scripts/run-frontend.sh --host 0.0.0.0`). `.venv/`
and `frontend/node_modules/` are gitignored.

### 4. Manual setup (alternative)

Backend using `uv` (includes dev tools for tests and linting):

```bash
cd backend
uv sync --all-extras --dev
cp .env.example .env   # optional; defaults work for local development
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
cp .env.example .env   # optional; VITE_API_BASE_URL defaults to http://localhost:8000
npm run dev
```

## Running Tests and CI Checks

CI runs on pushes and pull requests to `main` (`.github/workflows/ci.yml`) with three jobs:

- **Frontend CI**: install, lint/type-check (if configured), tests (if present), build.
- **Backend CI**: install, Ruff lint/format check (if configured), mypy (if configured), pytest.
- **Schema Validation**: auto-detects and validates Alembic migrations, Python schema/model modules, JSON schema files, and OpenAPI specs.

Run the same checks locally once the corresponding project exists:

```bash
# Frontend
cd frontend
npm run lint          # if configured
npm run type-check    # or: npx tsc --noEmit
npm test              # if configured
npm run build

# Backend
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy src       # or app/
uv run pytest -q

# Schema validation (examples)
uv run alembic heads
uv run alembic history
uv run python -m compileall alembic
```

## Deployment Notes

- No deployment pipeline is configured yet.
- Intended deployment model: separate frontend and backend deploys; backend runs DB migrations (Alembic) during release; secrets supplied via platform secret stores (never committed).
- Store original uploads/generated PDFs in Supabase Storage; persist only file references in the database.
- Enforce Supabase RLS on user-owned tables and validate ownership on the backend.

## Contributing / Workflow

- Follow `AGENTS.md` for product, security, and Git rules.
- Do not commit secrets or `.env` files.
- Inspect existing code before changing it; keep changes minimal and verified.
- Push/PR only when explicitly requested.

## License

No license file is currently defined. Add a `LICENSE` file before distributing.
