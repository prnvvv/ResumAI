# ResumAI Backend

FastAPI service for ResumAI. The first module is the resume ingestion pipeline: PDF/DOCX upload
validation, private storage, deterministic parsing, normalization, guest/ephemeral processing, and
authenticated per-user history. AI analysis, ATS simulation, and job matching are intentionally out
of scope here and integrate through a documented extraction contract.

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

- `app/routers/`: thin HTTP endpoints (`health_router.py`, `resume_router.py`)
- `app/schemas/`: Pydantic request/response models and field validators
- `app/services/`: use-case orchestration and ORM->response mapping
- `app/validators/`: upload/file detection and structural validation
- `app/parsers/`: PDF/DOCX parsers + parser registry
- `app/normalizers/`: deterministic extraction normalization
- `app/storage/`: private storage backend
- `app/database/`: SQLAlchemy models, repositories, session
- `app/domain/`: shared errors and status enums
- `app/core/`: config, auth, logging
- `tests/unit_testing/`: pure unit tests (auth decoding, validators, parsers)
- `tests/integration_testing/`: API tests (TestClient + SQLite + temporary storage)

Future AI/ATS modules will use Groq models via the Groq API; credentials come from environment
variables, never source code.

See [`docs/resume_ingestion.md`](docs/resume_ingestion.md#architecture) for the full tree.

## Documentation

See [`docs/resume_ingestion.md`](docs/resume_ingestion.md) for architecture, configuration, API
endpoints, error codes, security model, guest retention/cleanup, and the AI/ATS integration
contract.
