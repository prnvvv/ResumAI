# Resume Ingestion Pipeline

The resume ingestion module is the document front door for ResumAI. It accepts a PDF or DOCX
resume, validates and privately stores it, extracts text and tables deterministically, groups the
text into resume-like sections, and exposes a stable extraction contract for future AI analysis,
ATS simulation, and job-matching modules.

It deliberately does **not** score resumes, call an LLM, rewrite content, or implement ATS logic.
Nothing in this module infers skills, experience, or quality. Extracted text is returned verbatim
(trimmed and normalized for whitespace only), and section headings are deterministic groupings.

## Contents

- [Architecture](#architecture)
- [Local setup](#local-setup)
- [Configuration](#configuration)
- [Database](#database)
- [API endpoints](#api-endpoints)
- [Error envelope and codes](#error-envelope-and-codes)
- [Processing lifecycle](#processing-lifecycle)
- [Validation and security](#validation-and-security)
- [Guest access, retention, and cleanup](#guest-access-retention-and-cleanup)
- [Extraction contract](#extraction-contract)
- [AI / ATS integration contract](#ai--ats-integration-contract)
- [Frontend upload page](#frontend-upload-page)
- [Tests and checks](#tests-and-checks)
- [Known limitations](#known-limitations)

## Architecture

```
backend/
├── alembic/                         # Migration environment + 0001_resume_documents
├── app/
│   ├── main.py                      # App factory, middleware, error handlers, router wiring
│   ├── core/                        # Framework/config infrastructure (no business logic)
│   │   ├── auth.py                  # Supabase JWT verification (HS256 secret or JWKS)
│   │   ├── config.py                # pydantic-settings configuration
│   │   └── logging.py               # Structured logging setup
│   ├── domain/                      # Shared domain types and errors
│   │   ├── errors.py                # Safe application errors + error envelope builder
│   │   └── resume_status.py         # Processing stages + extraction warnings
│   ├── routers/                     # HTTP layer (thin; delegates to services)
│   │   ├── health_router.py         # /healthz, /readyz
│   │   └── resume_router.py         # /api/v1/resumes/* endpoints
│   ├── schemas/                     # Pydantic request/response validation
│   │   └── resume_schema.py         # Request/response models + field validators
│   ├── services/                    # Use-case orchestration (no SQL, no HTTP)
│   │   ├── resume_service.py        # Upload, authz, cleanup, preview, delete
│   │   └── resume_mapper.py         # ORM -> API response / integration payload mapping
│   ├── validators/                  # Input/file validation before parsing or storage
│   │   ├── file_detection.py        # Magic bytes, OOXML zip inspection, macro checks
│   │   └── resume_file_validator.py # Byte-level validation, PDF/DOCX structural checks
│   ├── parsers/                     # Format-specific extraction, HTTP/DB agnostic
│   │   ├── __init__.py              # ParserFactory registry (format -> parser)
│   │   ├── base.py                  # Parser protocol + neutral parsed types
│   │   ├── pdf_parser.py            # PyMuPDF text/table extraction
│   │   ├── docx_parser.py           # python-docx paragraphs/tables extraction
│   │   └── doc_parser.py            # Explicit rejection of legacy .doc
│   ├── normalizers/                 # Parser output -> normalized extraction
│   │   └── resume_normalizer.py     # Whitespace cleanup + deterministic section grouping
│   ├── storage/                     # Private document storage abstraction
│   │   └── local_storage.py         # Local private storage backend + factory
│   └── database/                    # Persistence layer (all SQLAlchemy access)
│       ├── base.py                  # Declarative Base + UTC timestamp helper
│       ├── session.py               # Engine/session factory, per-request session dep
│       ├── models/
│       │   └── resume_document.py   # resume_documents ORM model
│       └── repositories/
│           └── resume_repository.py # All resume_documents queries/mutations
└── tests/
    ├── conftest.py                    # Shared synthetic PDF/DOCX builders + API fixtures
    ├── unit_testing/                  # Pure/fast tests (no HTTP, no DB, no storage)
    │   ├── test_auth.py
    │   ├── test_resume_file_validator.py
    │   └── test_document_parsers.py
    └── integration_testing/           # FastAPI TestClient + SQLite + temp storage
        ├── test_auth_api.py
        └── test_resume_api.py
```

Dependency direction: `routers → schemas → services → (validators, parsers, normalizers, storage) → database`.
Routers stay thin; Pydantic schemas validate request/response data; services orchestrate use cases
and ownership checks; only repositories touch SQLAlchemy; parsers know nothing about HTTP, storage,
or the database. The future AI/ATS module should depend on `app.schemas.resume_schema` and
`get_integration_payload()` rather than re-reading files or querying parser internals.
Parsers know nothing about HTTP, storage, or the database. The future AI/ATS module should depend
on `schemas.py` and `get_integration_payload()` rather than re-reading files or querying parser
internals.

### Processing model

Ingestion runs synchronously inside the upload request so the client receives a completed
document (or a safe failure) in one round trip. The status column still models the full lifecycle
so a future background worker can be introduced without changing the API shape. Stages are
persisted as they occur:

```
pending → validating → storing → parsing → normalizing → completed
                                                     └──→ failed
```

The parser runs in a `ThreadPoolExecutor` with `PARSER_TIMEOUT_SECONDS` as the timeout.

### Storage

`LocalStorage` stores files under `STORAGE_DIR` with randomized names and no user-controlled path
segments:

```
users/{user_id}/{document_id}/{random_hex}.{ext}
guests/{document_id}/{random_hex}.{ext}
```

Only the relative storage key is persisted (`resume_documents.storage_path`); it is never returned
by any endpoint. The original binary is never stored in the database. The storage abstraction is
intentionally small (`save`, `delete`, `resolve_path`) so a Supabase Storage backend can be added
later without changing ingestion logic.

## Local setup

Prerequisites: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
cd backend
cp .env.example .env
uv sync --all-extras --dev
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

The default configuration uses SQLite (`./var/resumai.db`) and local storage (`./var/storage`),
both git-ignored. Interactive API docs are available at `http://localhost:8000/docs`.

Health probes:

- `GET /healthz` → `{"status": "ok"}` (liveness)
- `GET /readyz` → `{"status": "ready"}` after a database `SELECT 1`

## Configuration

Environment variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_ENV` | `development` | Runtime environment label. |
| `LOG_LEVEL` | `INFO` | Logging level. |
| `DATABASE_URL` | `sqlite:///./var/resumai.db` | SQLAlchemy URL. |
| `AUTO_CREATE_TABLES` | `true` | Create tables at startup for local dev. Set `false` in production and run migrations. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed frontend origins. |
| `STORAGE_BACKEND` | `local` | Storage backend. Only `local` is implemented. |
| `STORAGE_DIR` | `./var/storage` | Root directory for private local storage. |
| `MAX_UPLOAD_BYTES` | `10485760` (10 MB) | Maximum accepted upload size. |
| `GUEST_RETENTION_HOURS` | `24` | Guest document lifetime before purge. |
| `PARSER_TIMEOUT_SECONDS` | `15` | Parser execution timeout. |
| `MAX_ZIP_UNCOMPRESSED_BYTES` | `52428800` (50 MB) | Zip-bomb ceiling for DOCX archives. |
| `SUPABASE_JWT_SECRET` | empty | HS256 secret for verifying Supabase access tokens (legacy JWT secret). |
| `SUPABASE_URL` | empty | Supabase project URL; used for JWKS verification (RS256/ES256) when no secret is set. |
| `SUPABASE_SERVICE_ROLE_KEY` | empty | Reserved for a future Supabase Storage backend; never sent to the client. |
| `STORAGE_BUCKET` | empty | Reserved for a future Supabase Storage backend. |

Auth behavior:

- No `Authorization` header → treated as a guest.
- `Authorization: Bearer <token>` with `SUPABASE_JWT_SECRET` set → verified with HS256, audience
  `authenticated`.
- With only `SUPABASE_URL` set → verified via `{SUPABASE_URL}/auth/v1/.well-known/jwks.json`
  (RS256/ES256).
- If neither is configured, any Bearer token is rejected with `401 unauthorized`; guests keep
  working.

## Database

Table `resume_documents` (migration `alembic/versions/0001_create_resume_documents.py`):

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `VARCHAR(36)` PK | UUID string. |
| `user_id` | `VARCHAR(64)` nullable | Authenticated Supabase user id; `NULL` for guests. Never taken from the client body. |
| `filename` | `VARCHAR(255)` | Sanitized original filename (basename only) for display/download. |
| `file_type` | `VARCHAR(16)` | `pdf` or `docx`. |
| `mime_type` | `VARCHAR(128)` | Validated MIME type. |
| `file_size` | `INTEGER` | Byte size. |
| `page_count` | `INTEGER` nullable | PDF page count; `NULL` for DOCX. |
| `storage_path` | `VARCHAR(512)` | Private storage key; never exposed. |
| `checksum` | `VARCHAR(64)` | SHA-256 of the uploaded bytes. |
| `processing_status` | `VARCHAR(32)` | Lifecycle status. |
| `progress_stage` | `VARCHAR(32)` | Human-readable stage. |
| `error_code`, `error_message` | nullable | Safe error info for failed documents. |
| `extracted_text` | `TEXT` nullable | Normalized raw text. |
| `parsed_data` | `JSON` nullable | Pages, sections, tables, extraction metadata. |
| `job_context` | `JSON` nullable | Optional job fields supplied at upload. |
| `extraction_metadata` | `JSON` nullable | Warnings, method, processing time. |
| `guest_token_hash` | `VARCHAR(64)` nullable | SHA-256 hash of the one-time guest token. |
| `expires_at` | `DATETIME` nullable | Guest expiry timestamp. |
| `created_at`, `updated_at` | `DATETIME` | UTC timestamps. |

Indexes: `(user_id, created_at)`, `checksum`, `expires_at`, plus `user_id`.

Migrations:

```bash
cd backend
uv run alembic upgrade head
uv run alembic heads      # 0001_resume_documents (head)
```

## API endpoints

Base prefix: `/api/v1`. All errors use the envelope described below. Every response includes
`X-Request-ID` (echoing a safe incoming value or generating a new one).

### `POST /api/v1/resumes/upload`

Multipart form data:

| Field | Required | Limits |
| --- | --- | --- |
| `file` | yes | One PDF or DOCX file, ≤ 10 MB. |
| `job_description` | no | ≤ 50,000 chars. |
| `target_role` | no | ≤ 200 chars. |
| `company_name` | no | ≤ 200 chars. |
| `experience_level` | no | ≤ 50 chars. |
| `additional_context` | no | ≤ 5,000 chars. |

Blank string fields are stored as `null`.

- Guest: creates a temporary document and returns a one-time `guest_access_token` in the response.
  Send it as `X-Guest-Token` on subsequent requests. The token is not stored in plaintext.
- Authenticated: document is tied to the verified JWT `sub` and appears in the user's history.
  Re-uploading identical bytes (same SHA-256) for the same user returns the existing document with
  `deduplicated: true`.

Success: `201 Created` with a `ResumeIngestionResponse`:

```json
{
  "document_id": "6f1c...",
  "status": "completed",
  "progress_stage": "completed",
  "file": {
    "filename": "resume.pdf",
    "format": "pdf",
    "mime_type": "application/pdf",
    "size_bytes": 48213,
    "page_count": 1,
    "checksum": "9f2c..."
  },
  "extraction": {
    "raw_text": "ADA LOVELACE\n...",
    "pages": [{ "page_number": 1, "text": "ADA LOVELACE\n..." }],
    "sections": [
      { "heading": "Experience", "content": "Software Engineer...", "page_number": 1 }
    ],
    "tables": []
  },
  "job_context": {
    "job_description": "Backend engineer role",
    "target_role": "Software Development Engineer",
    "company_name": "Google",
    "experience_level": "entry-level",
    "additional_context": "Interested in backend development"
  },
  "metadata": {
    "warnings": [],
    "extraction_method": "pymupdf",
    "processing_time_ms": 42
  },
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z",
  "deduplicated": false,
  "guest_access_token": "one-time-token-or-null"
}
```

`guest_access_token` is only present for guest uploads.

Example:

```bash
curl -X POST http://localhost:8000/api/v1/resumes/upload \
  -F "file=@resume.pdf;type=application/pdf" \
  -F "target_role=Backend Engineer" \
  -F "company_name=Acme Labs"
```

### `GET /api/v1/resumes`

Authenticated users only. Returns the caller's documents, newest first.

Query parameters: `limit` (1–100, default 20), `offset` (≥ 0, default 0).

```json
{
  "items": [
    {
      "document_id": "6f1c...",
      "filename": "resume.pdf",
      "format": "pdf",
      "mime_type": "application/pdf",
      "size_bytes": 48213,
      "page_count": 1,
      "checksum": "9f2c...",
      "status": "completed",
      "progress_stage": "completed",
      "target_role": "Backend Engineer",
      "company_name": "Acme Labs",
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    }
  ],
  "total": 1
}
```

Guests receive `401 unauthorized`.

### `GET /api/v1/resumes/{document_id}/status`

Owner (Bearer token) or guest token holder (`X-Guest-Token`). Returns lifecycle status and, for
failed documents, a safe error object.

```json
{
  "document_id": "6f1c...",
  "status": "completed",
  "progress_stage": "completed",
  "error": null,
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z"
}
```

### `GET /api/v1/resumes/{document_id}`

Owner or guest token holder. Returns the full `ResumeIngestionResponse`. `409 not_ready` while
processing, `422 document_failed` for failed documents, `404 not_found` when not found or not
owned.

### `GET /api/v1/resumes/{document_id}/preview`

Owner or guest token holder. Streams the original stored file inline with its validated MIME type.
Headers include `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store`, and
`Referrer-Policy: no-referrer`. Storage paths are never exposed.

### `DELETE /api/v1/resumes/{document_id}`

Owner or guest token holder. Deletes the stored file and database row. Returns `204 No Content`.
Returns `404 not_found` if the caller is not authorized.

### Authorization summary

| Endpoint | Guest | Authenticated |
| --- | --- | --- |
| `POST /resumes/upload` | Yes + token | Yes |
| `GET /resumes` | `401` | Own documents only |
| `GET /resumes/{id}` | Token required | Owner only |
| `GET /resumes/{id}/status` | Token required | Owner only |
| `GET /resumes/{id}/preview` | Token required | Owner only |
| `DELETE /resumes/{id}` | Token required | Owner only |

Unauthorized cross-user or wrong-token access returns `404 not_found` rather than revealing that a
document exists. The backend never accepts a `user_id` from the client.

## Error envelope and codes

```json
{
  "error": {
    "code": "unsupported_extension",
    "message": "Unsupported file extension. Upload a PDF or DOCX resume.",
    "details": { "...": "optional" },
    "request_id": "req-123"
  }
}
```

| Code | HTTP | Meaning |
| --- | --- | --- |
| `empty_file` | 400 | Zero-byte upload. |
| `file_too_large` | 413 | Exceeds `MAX_UPLOAD_BYTES`. |
| `unsupported_extension` | 415 | Extension is not `.pdf` or `.docx`. |
| `unsupported_mime_type` | 415 | Declared MIME type is not PDF/DOCX. |
| `file_type_mismatch` | 415 | Extension and declared MIME disagree. |
| `invalid_file_signature` | 415 | Magic bytes do not match a PDF or OOXML/DOCX container. |
| `legacy_doc_unsupported` | 415 | `.doc` upload; export to PDF/DOCX first. |
| `macro_enabled_document` | 415 | DOCX contains `vbaProject.bin` or macro-enabled content types. |
| `archive_not_allowed` | 415 | Plain ZIP or non-DOCX archive. |
| `corrupted_document` | 422 | PDF/DOCX structure cannot be opened; nothing persisted. |
| `pdf_password_protected` | 422 | Encrypted PDF; rejected before persistence. |
| `validation_error` | 422 | Invalid form/query fields; `details.fields` maps field → message. |
| `parser_timeout` | 504 | Parser exceeded `PARSER_TIMEOUT_SECONDS`; row marked failed and file removed. |
| `not_found` | 404 | Missing document or caller lacks ownership. |
| `unauthorized` | 401 | Missing/invalid Bearer token or unconfigured auth. |
| `not_ready` | 409 | Document is still processing. |
| `document_failed` | 422 | Stored document failed processing. |
| `storage_error` | 503 | Stored object could not be written; nothing persisted. |
| `database_error` | 503 | Database write failed; orphan file cleanup attempted. |
| `internal_error` | 500 | Safe fallback; internals are logged, never returned. |

Validation, signature, archive, macro, corruption, and password errors are raised **before** any row
or stored file is created. Parser and timeout failures that occur after storage mark the row
`failed`, remove the stored object, and return the safe error.

## Processing lifecycle

1. **Validate request fields** (`JobContext` limits, `Content-Length` pre-check).
2. **Byte validation** (empty, size, extension, MIME, signature, DOCX zip structure, macro check,
   zip-bomb ceiling, PDF encryption/corruption probe).
3. **Checksum + dedupe** (authenticated completed documents only).
4. **Store** private randomized file.
5. **Persist** row as processing, then advance stages (`validating`, `storing`, `parsing`,
   `normalizing`).
6. **Parse** with format parser in a timeout-guarded worker thread.
7. **Normalize** whitespace and group text into deterministic sections.
8. **Complete** with `raw_text`, pages, sections, tables, warnings, and timing.

Non-fatal extraction warnings (status still `completed`):

| Warning | Meaning |
| --- | --- |
| `scanned_pdf_no_extractable_text` | PDF has pages but no extractable text (e.g., scanned images). |
| `empty_document` | No extractable text in the document. |
| `empty_pages_present` | One or more PDF pages yielded no text. |
| `docx_no_paragraphs` | DOCX contained tables but no paragraphs. |

## Validation and security

- **One file per request**; file bytes are read into memory with a hard size cap.
- **Extension + declared MIME + magic bytes** must all agree. MIME is normalized (case/parameters).
- **PDF**: `%PDF-` signature, PyMuPDF open probe, encryption rejected.
- **DOCX**: ZIP signature + OOXML `[Content_Types].xml` and `word/document.xml` required. Plain
  ZIPs, macro-enabled files, archives with excessive entry counts, and archives whose uncompressed
  size exceeds `MAX_ZIP_UNCOMPRESSED_BYTES` are rejected. Archives are only inspected, never
  extracted to disk.
- **Legacy `.doc`** gets a clear `legacy_doc_unsupported` message and is never parsed.
- **Filenames**: sanitized to basename with unsafe characters removed; never used for storage paths.
- **Storage keys**: server-generated UUIDs and random hex names under a configured root; path
  resolution verifies the resolved path stays inside `STORAGE_DIR`.
- **Parsers** read bytes in memory; temp files for validation are removed on all paths. Parser
  failures do not expose stack traces, filesystem paths, or library internals.
- **Auth**: JWTs are verified server-side; ownership is enforced in the service layer for every
  read/preview/delete. Guest tokens are 256-bit random values, sent only once, compared in constant
  time against a SHA-256 hash, and expire.
- **Untrusted input**: extracted text is returned only as JSON data. The frontend renders DOCX
  previews only after a strict tag allowlist sanitization and never runs document content.
- **No malware scanning is performed or claimed.** Signature and structural checks are format
  validation, not antivirus.

## Guest access, retention, and cleanup

- Guests upload without an account and receive a one-time `guest_access_token` (sent as
  `X-Guest-Token`). Without it, guest status/parsed/preview/delete requests return `404 not_found`.
- Guest records are created with `expires_at = now + GUEST_RETENTION_HOURS` and are not included in
  any list endpoint.
- Expired guest documents are hidden immediately by authorization checks and purged (DB row and
  stored file) opportunistically at application startup and during each upload.
- `cleanup_expired_guests(session, storage)` is a standalone function and can be wired to a cron
  job later.
- Guests are never deduplicated.

## Extraction contract

`Extraction` in `schemas.py`:

- `raw_text`: normalized extracted text (`\n` line breaks, collapsed intra-line whitespace).
- `pages`: list of `{page_number, text}` (empty for DOCX).
- `sections`: list of
  `{heading, content, page_number, canonical_name, entries, subsections, raw_text,
  page_start, page_end, detection_method, confidence}` groups detected from common resume
  headings (summary, experience, education, skills, projects, certifications, achievements, etc.)
  and bold/heading styles. Text before the first heading is stored under `Header`. Headings without
  content keep an empty `content`.
  - Original headings and canonical names are both preserved. Combined headings map to one
    canonical section (for example `WORK EXPERIENCE & LEADERSHIP` -> `work_experience`), while
    standalone `Leadership`, `Achievements`, and `Certifications` stay distinct.
  - `entries` contains deterministic, best-effort structured records extracted from the section
    text; `raw_text` always preserves the source text for traceability.
  - `subsections` captures nested groups such as bold skill categories under `SKILLS`
    (`Languages`, `Web Frameworks`, ...) without turning them into top-level sections. Arbitrary
    skill category names are preserved, including wrapped value lines and bulleted values.
  - Experience entries expose `organization`, `role`, `title`, `location`, dates, `date`,
    `entry_type`/`type` (`internship`, `leadership`, `employment`, ...), `description`,
    `technologies`, and `raw_text`. Standalone role/date/location annotation lines attach to the
    current entry instead of starting a new one.
  - Education entries expose `institution`, `degree`, `field_of_study`, `location`, dates,
    `graduation_date`, `gpa`, `score`, `relevant_coursework`, `details`, and `raw_text`.
    Institution-first and degree-first layouts, score/location metadata, and grouped school
    lines are supported without merging separate degrees.
  - Project entries separate optional `metadata` (for example `Tech stack: ...` or
    `Award: ...`) from `description`, and expose `technologies`, dates, `url`, `achievements`,
    and `raw_text`. A grouped `Additional Projects` block is split only on unambiguous
    independent entry boundaries; wrapped prose stays grouped under one entry.
  - Achievement entries expose `entry_type`/`type` (`achievement`, `award`, `patent`,
    `certification`), `title`, `description`, dates, `identifier`, and `patent_number` when
    parseable. Inline nested certifications inside a combined `Achievements & Certifications`
    section are split into independent entries with `entry_type: "certification"`,
    `group_title: "Certifications"`, a `name`/`title`, and an `issuer` when parseable. Mixed
    achievements/certifications also produce `Achievements` and `Certifications` subsections.
    Achievement metadata parentheticals (for example `(Patent No: ...)`) stay in the
    description and raw text while the entry title stays clean.
  - `COURSEWORK` / `Relevant Coursework` headings produce one entry per course; `CLUB
    ACTIVITIES` / extracurricular headings group organization and role lines into
    `organization`/`role` entries with `entry_type` `leadership` or `extracurricular`.
  - Original numbering, bullet wording, side-by-side metadata, and wrapped lines remain in
    `raw_text`; bullet markers may be stripped from structured fields only.
- `validation` (available on `NormalizedExtraction` from `normalize_document`, not persisted or
  returned by the API) reports content preservation separately from classification quality:
  - `content_preservation`: `source_line_count`, `preserved_line_count`, `preservation_ratio`,
    `missing_lines`, `duplicate_lines`, `unexpected_lines`, `passed`.
  - `classification`: `classified_line_count`, `unclassified_line_count`,
    `candidate_heading_count`, `section_count`, `incorrect_section_assignments`,
    `accidental_merges`, `passed`.
  - Content preservation verifies every source line survives into section raw text, headings,
    unclassified content, or tables; a missing or duplicated line fails preservation without
    changing classification metrics. Classification validation flags heading/taxonomy
    mismatches, entry content outside its section, and merged numbered entries.
  - Body lines, lowercase sentence fragments (for example `research.`), and numbered entry
    titles are not promoted to section headings; plain title-case aliases are accepted only
    when heading-like.
- `tables`: list of `{page_number, rows}` (PDF tables when detectable; DOCX tables always
  preserved). DOCX table rows are also appended to `raw_text` as `cell | cell` lines so no text is
  lost.

`metadata` carries `warnings`, `extraction_method` (`pymupdf`, `python-docx`, or `null` for empty
documents), and `processing_time_ms`.

DOCX documents have `page_count: null` and `pages: []` because DOCX has no fixed pagination.

## AI / ATS integration contract

The ingestion module is intentionally independent of analysis. A future AI/ATS module should treat
the extraction as read-only input and never re-implement parsing.

### Programmatic entry point

```python
from app.database.models import ResumeDocument
from app.services.resume_service import get_integration_payload

payload = get_integration_payload(document)
# Raises NotReadyError unless document.processing_status == "completed".
```

`get_integration_payload` returns a JSON-serializable dict matching
`IntegrationExtractionPayload`:

```json
{
  "document_id": "6f1c...",
  "raw_text": "...",
  "pages": [{ "page_number": 1, "text": "..." }],
  "sections": [{ "heading": "Experience", "content": "...", "page_number": 1 }],
  "tables": [],
  "job_context": {
    "job_description": null,
    "target_role": "Backend Engineer",
    "company_name": null,
    "experience_level": null,
    "additional_context": null
  },
  "metadata": {
    "format": "pdf",
    "page_count": 1,
    "warnings": []
  }
}
```

Future AI/ATS modules will use **Groq models through the Groq API**. Read credentials from
environment variables (never hardcode keys in code, tests, or docs), keep provider calls behind a
service boundary, and validate structured model output before returning it to clients.

Contract rules for consuming modules:

1. **Traceability**: every analysis finding should reference a `document_id` and, where possible,
   an extracted section heading/page. Do not assert facts absent from `raw_text`/`sections`.
2. **No invented facts**: AI recommendations must be grounded in the extracted text and profile
   data; ingestion never infers skills or metrics.
3. **Job context is optional**: analysis must run when all `job_context` fields are `null`.
4. **Warnings are meaningful**: if `scanned_pdf_no_extractable_text` or `empty_document` is
   present, the AI layer should report low-confidence/insufficient text rather than hallucinate.
5. **No UI/analysis coupling**: ingestion returns neutral structure; scores, ATS simulation, and
   recommendations belong to separate modules and separate response models.
6. **Versioning**: if the extraction shape changes, add fields compatibly and document them here
   before downstream modules rely on them.
7. **Privacy**: never log `raw_text`, contact details, or job descriptions at info level; analysis
   results must enforce the same owner/guest authorization rules as ingestion.

A future AI analysis module can add its own table keyed by `document_id` (foreign key to
`resume_documents.id`) and expose endpoints under `/api/v1/analyses`, without modifying the
ingestion schema beyond additive migrations.

## Frontend upload page

Route: `/upload` (`frontend/src/pages/upload/UploadPage.tsx`).

- Drag-and-drop or browse, single file, client-side validation mirroring the backend (10 MB,
  PDF/DOCX, clear `.doc` message).
- Single-page desktop layout (`100dvh`, no page scroll) with the upload card on the left and the
  optional job questions on the right; mobile/tablet scrolls normally. No preview is rendered before
  uploading and processing.
- Optional experience-level options: Student, Fresher, Entry Level, Mid Level, Senior Level, Other.
- XHR upload with real progress; cancel support.
- After ingestion the page swaps to a split result view: left panel shows the backend-served
  preview of the uploaded document (PDF in an iframe; DOCX via lazily imported `mammoth`
  converted to HTML, then sanitized with a strict tag allowlist that drops all attributes, links,
  images, and scripts); right panel shows submitted optional job answers, metadata (document
  ID/status), warnings, collapsible extracted pages and detected sections, tables, copyable raw
  extracted text, guest delete, and deduplication notices.
- Authenticated users open private history (view, preview, delete) from the header **History**
  button in a native modal dialog; guests get inline sign-in links.
- Uses `VITE_API_BASE_URL` (default `http://localhost:8000`) and the existing Supabase
  `useAuthSession` hook for Bearer tokens. Guest uploads store their document ID + guest token in
  `sessionStorage` only so a refresh in the same session can restore the result via the authorized
  guest token; closing the session drops it.
- Optional experience-level options: Student, Fresher, Entry Level, Mid Level, Senior Level, Other.
- Full frontend module documentation: `frontend/docs/resume-upload.md`.

## Logging

Structured INFO/WARNING/ERROR logs for ingestion are emitted to the backend terminal without
logging resume contents, tokens, or credentials: `api.request_started/completed` (method, path,
status code, duration, request ID), `upload_received`, `validation_completed` (format, size),
`document_received`, `storage_started/completed`, `parser_selected`, `parsing_started/completed`
(pages, blocks, method), `normalization_completed` (sections, tables, characters, warnings),
`completed` (duration), plus failure/dedup/cleanup events.

## Database alignment

`alembic upgrade head` creates `resume_documents` and all indexes; `alembic check` reports no drift
against the SQLAlchemy model. Guest rows have `user_id = NULL`, a hashed one-time guest token, and
`expires_at` for cleanup; authenticated rows store `user_id` and persist for history/future
versioning tables keyed by `resume_documents.id`. If a local development DB was previously created
by `AUTO_CREATE_TABLES=true` before Alembic ran, reconcile it once with `uv run alembic stamp head`
before `uv run alembic upgrade head`.

## Tests and checks

```bash
cd backend
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run alembic heads
```

The suite covers byte validation, PDF/DOCX parser edge cases (multi-page, scanned/empty, encrypted,
malformed, tables, macros, zip bombs), API success/error contracts, guest token authorization,
cross-user isolation, deduplication, storage/database/timeout failure cleanup, expired guest purge,
JWT verification, health probes, OpenAPI exposure, layout-aware multi-column/sidebar/multipage
section extraction, typed entry extraction (education, experience, projects, skills, coursework,
achievements, certifications, extracurriculars), conservative `Additional Projects` grouping, and
content-preservation vs classification validation diagnostics.

## Known limitations

- **Synchronous processing**: large resumes occupy the request until parsing finishes. The
  lifecycle columns allow moving parsing to a worker later while keeping the API contract.
- **Local storage only**: `STORAGE_BACKEND=local` is implemented. Supabase Storage is a planned
  plug-in via the storage interface; `SUPABASE_SERVICE_ROLE_KEY` and `STORAGE_BUCKET` are reserved.
- **SQLite default**: suitable for local development; production should point `DATABASE_URL` at
  PostgreSQL. JSON columns use SQLAlchemy's generic JSON type (not PostgreSQL `JSONB` yet).
- **Live Supabase auth not exercised in CI**: JWT verification is unit-tested with HS256 tokens
  and dependency overrides; no live Supabase project credentials are available in the test
  environment. JWKS path is implemented but not integration-tested.
- **No OCR**: scanned/image-only PDFs complete with `scanned_pdf_no_extractable_text` and empty
  text rather than running OCR.
- **No malware scanning**: format validation only; do not treat an accepted upload as virus-free.
- **No AI, ATS, scoring, job matching, rewriting, or LaTeX**: intentionally out of scope for this
  pipeline; see the integration contract above.
- **Row-level security not configured in SQLite**: ownership is enforced in the backend service
  layer. When moving to Supabase Postgres, add RLS policies on `resume_documents` keyed to
  `auth.uid()` as defense in depth.
