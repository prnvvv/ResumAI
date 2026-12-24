# ResumAI Backend

FastAPI service for ResumAI. The resume ingestion pipeline handles PDF/DOCX upload validation,
private storage, deterministic parsing, normalization, guest/ephemeral processing, and
authenticated per-user history. The evaluation layer consumes its documented extraction contract to
produce three independent scores (Resume Quality, Job Compatibility, and a text-based ATS parseability
simulation) using deterministic scoring plus Groq semantic classification and evidence only.

## Quick start

From the repository root, every run script invokes `scripts/ensure-venv.sh` automatically
before booting and keeps a root `.venv` in sync with `requirements.txt` (no separate setup step):

```bash
./scripts/run-all.sh          # run frontend + backend together
./scripts/run-backend.sh      # backend only
./scripts/run-frontend.sh     # frontend only
```

Or with `uv` from `backend/`:

```bash
cd backend
cp .env.example .env
uv sync --all-extras --dev
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

- API docs: http://localhost:8000/docs
- Health: `GET /healthz`, `GET /readyz`

## Checks

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run alembic heads
```

## Architecture

Layer-first modular monolith (backend-only):

```
routers -> schemas (Pydantic) -> services -> validators / parsers / normalizers / storage -> database
```

- `app/routers/`: thin HTTP endpoints (`health_router.py`, `resume_router.py`, `analysis_router.py`)
- `app/schemas/`: Pydantic request/response models and field validators
- `app/services/`: use-case orchestration, ORM->response mapping, and `analysis/` scoring modules
- `app/ai/`: centralized Groq client and versioned evaluation prompts
- `app/validators/`: upload/file detection and structural validation
- `app/parsers/`: PDF/DOCX parsers + parser registry
- `app/normalizers/`: deterministic extraction normalization
- `app/storage/`: private storage backend
- `app/database/`: SQLAlchemy models, repositories, session
- `app/domain/`: shared errors and status enums
- `app/core/`: config, auth, logging
- `tests/unit_testing/`: pure unit tests (auth, validators, parsers, deterministic/semantic scoring)
- `tests/integration_testing/`: API tests (TestClient + SQLite + temporary storage)

Groq credentials come from environment variables (`GROQ_API_KEY`, server-side only), never source
code or the frontend.

See [`docs/resume_ingestion.md`](docs/resume_ingestion.md#architecture) for the ingestion tree and
[`docs/resume_evaluation.md`](docs/resume_evaluation.md#architecture) for the evaluation tree.

## Documentation

- [`docs/resume_ingestion.md`](docs/resume_ingestion.md): ingestion architecture, configuration, API
  endpoints, error codes, security model, guest retention/cleanup, and extraction contract.
- [`docs/resume_evaluation.md`](docs/resume_evaluation.md): evaluation pipeline, rubric weights and
  criteria, Groq safeguards, API endpoints, caching, and limitations.
