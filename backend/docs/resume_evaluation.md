# Resume Evaluation Layer

The evaluation layer produces **three independent, explainable scores** for an already ingested
resume: **Resume Quality**, **Job Compatibility**, and **ATS Compatibility**. It treats the
extraction contract from [`resume_ingestion.md`](resume_ingestion.md#extraction-contract) as its
only input and never re-reads or modifies uploaded files, parsers, or the ingestion migration.

There is deliberately **no collapsed `overall_score`**. Scores are computed deterministically;
Groq is used only for conservative semantic classification, evidence selection, and explanation.
The LLM never assigns final scores.

## Contents

- [Design principles](#design-principles)
- [Pipeline](#pipeline)
- [Architecture](#architecture)
- [Rubric and scoring](#rubric-and-scoring)
- [Semantic classification and safeguards](#semantic-classification-and-safeguards)
- [Configuration](#configuration)
- [API endpoints](#api-endpoints)
- [Persistence and caching](#persistence-and-caching)
- [Error codes](#error-codes)
- [Tests and checks](#tests-and-checks)
- [Limitations](#limitations)

## Design principles

1. Analyze before recommending; do not generate suggestions for their own sake.
2. Respect the user's existing resume: recommendations always require explicit approval and never
   auto-apply to the master professional profile.
3. Never fabricate skills, metrics, credentials, experience, or qualifications.
4. Distinguish actual deficiencies from optional enhancements; explicitly say when a resume is
   already strong and no major changes are needed.
5. Missing inputs are excluded from applicable weights, never auto-scored zero.
6. Job descriptions are optional; Job Compatibility is `not_evaluated` (score `null`) when no JD
   or target role is available.
7. `not_detected` means no supporting evidence was found in the supplied document text, **not**
   that the candidate lacks the skill.
8. ATS Compatibility is a **text-based parseability simulation** from the existing extraction. It
   does not reproduce or claim to match any vendor ATS algorithm or screening decision.

## Pipeline

```
extraction payload
  └─ EvidenceIndex (verbatim quote verification + quote claims)
  └─ deterministic JD requirement decomposition (required/preferred, keywords)
  └─ deterministic checks
       ├─ Resume Quality (impact, completeness, clarity, coherence, presentation)
       └─ ATS Compatibility (extractability, section recognition, structure, hygiene)
  └─ at most ONE Groq JSON-mode call (classification + evidence + rationale only)
  └─ deterministic reconciliation (quote verification, unsupported claims dropped/downgraded)
  └─ deterministic Job Compatibility scoring
       ├─ requirement coverage (explicit=1.0, strong_semantic=0.85, partial_semantic=0.60,
        not_detected=0; low-confidence semantic credit capped)
       ├─ evidence strength (content-based tiers from verified quotes, independent of section label)
       ├─ residual keyword alignment (terms not already consumed by coverage)
       └─ seniority alignment (stated level / explicit date-range spans)
  └─ evidence-backed recommendations (approval required)
  └─ structured EvaluationReport (three dimensions + confidence + coverage + versions + disclaimers)
```

Every report stores `versions.rubric_version` (`1.1.0`), `versions.prompt_version` (`2.0.0`),
`versions.deterministic_version` (`2.1.0`), and the Groq `model` when semantic classification
succeeded. Dimension confidence combines input quality (extraction warnings and text volume),
criterion support, and semantic availability. Reports with low confidence are marked
`low_confidence`.

Each dimension also exposes `evaluation_coverage` (applicable criteria count, total criteria, and
applicable weight percent) **separately from `score` and `confidence`**. Renormalizing away
inapplicable criteria never auto-scores missing data as zero and never multiplies the score by
coverage; coverage is reported so partial evaluations remain visible. Criterion and dimension
scores are whole numbers (0–100) to avoid false precision from proxy-based signals.

## Architecture

```
backend/
├── alembic/versions/0002_create_resume_analyses.py  # resume_analyses table (FK cascade)
├── alembic/versions/0003_add_cacheable_to_resume_analyses.py  # degraded-report retry flag
├── app/
│   ├── ai/
│   │   ├── groq_client.py          # Centralized httpx REST client, retries, JSON mode, usage
│   │   └── prompts.py              # Versioned prompts + untrusted input sanitization
│   ├── domain/analysis_errors.py   # Safe evaluation error codes
│   ├── routers/analysis_router.py  # /api/v1/resumes/{id}/analyses/*
│   ├── schemas/analysis_schema.py  # Report schemas + strict Llm* output contracts
│   ├── services/
│   │   ├── analysis_service.py     # Authorization, cache hash, persistence, history
│   │   └── analysis/
│   │       ├── rubric.py           # Single source of weights + documented criteria
│   │       ├── scoring.py          # Deterministic normalization, confidence, weights
│   │       ├── evidence.py         # EvidenceIndex, quote claims, keyword utilities
│   │       ├── evidence_tiers.py   # Content-based evidence tier classification
│   │       ├── deterministic_evaluator.py  # Quality + ATS feature extraction and criteria
│   │       ├── requirements.py     # JD requirement decomposition, keywords, seniority
│   │       ├── semantic_evaluator.py       # Single Groq call + reconciliation
│   │       ├── job_compatibility.py        # Coverage, evidence strength, residual keywords
│   │       ├── recommendations.py  # Evidence-backed approval-required suggestions
│   │       └── report_builder.py   # Full pipeline orchestration
│   └── database/
│       ├── models/resume_analysis.py
│       └── repositories/resume_analysis_repository.py
└── tests/
    ├── fixtures/evaluation_data.py            # Fixed resume/JD fixtures + expected classifications
    ├── unit_testing/test_evaluation_deterministic.py
    ├── unit_testing/test_evaluation_semantic.py
    ├── unit_testing/test_evaluation_regression.py
    ├── unit_testing/test_evaluation_v2.py
    └── integration_testing/test_analysis_api.py
```

## Rubric and scoring

Default weights live in `app/services/analysis/rubric.py` and sum to 100 per dimension. Each
criterion has a rule ID, label, and documented description included in the rubric module. Criterion
scores are normalized to 0–100; applicable weighted contributions are renormalized when a criterion
is inapplicable (missing data), and each dimension score is the weighted sum of its criteria.

| Dimension | Criterion | Weight | Rule ID | Deterministic signal |
| --- | --- | ---: | --- | --- |
| Resume Quality | Impact | 30 | `RQ-IMPACT-1` | Distinct quantified and action-led bullets (disjoint sets) |
| Resume Quality | Completeness | 25 | `RQ-COMPLETE-1` | Non-empty core sections (Header/contact, Experience, Education, Skills) + optional sections |
| Resume Quality | Clarity | 20 | `RQ-CLARITY-1` | Starts at 100; bounded penalties for long lines and long average line length |
| Resume Quality | Coherence | 15 | `RQ-COHERENCE-1` | Standard heading order and heading count |
| Resume Quality | Presentation (text-observable structure) | 10 | `RQ-PRESENT-1` | Bullet marker consistency (70%) and heading grouping (30%, neutral when <2 headings) |
| ATS Compatibility | Extractability | 35 | `ATS-EXTRACT-1` | Extraction warnings, text volume, extraction method; scanned/empty hard-capped |
| ATS Compatibility | Section recognition | 25 | `ATS-SECTION-1` | Non-empty standard headings recognized by the normalizer |
| ATS Compatibility | Structural signal recognition (`machine_readable_structure`) | 20 | `ATS-STRUCT-1` | Parseable achievement bullets, numbered entry titles, date ranges, distinct contact cues |
| ATS Compatibility | Text hygiene | 20 | `ATS-HYGIENE-1` | Truncation, encoding/control artifacts, repetition, unusual length |
| Job Compatibility | Requirement coverage | 50 | `JC-COVERAGE-1` | Weighted explicit/strong_semantic/partial_semantic/not_detected (required 2x, preferred 1x) |
| Job Compatibility | Evidence strength | 25 | `JC-EVIDENCE-1` | Content-based evidence tiers from verified quotes; no section-label penalty or hard cap |
| Job Compatibility | Keyword alignment | 15 | `JC-KEYWORD-1` | Residual JD keywords not consumed by requirement coverage |
| Job Compatibility | Seniority alignment | 10 | `JC-SENIORITY-1` | Explicit target level/years vs resume date spans and seniority cues |

`EVALUATION_WEIGHTS_JSON` overrides individual weights (unknown criteria, invalid JSON, or a
non-positive total are rejected with `evaluation_unavailable`). The `machine_readable_structure`
key is retained for backward-compatible overrides while its display label is
**Structural signal recognition**. Each report records the rubric version so historical reports
remain interpretable after rubric changes.

### Requirement coverage and evidence strength (v2)

- Coverage credits: `explicit` 1.0, `strong_semantic` 0.85, `partial_semantic` 0.60,
  `not_detected` 0. Legacy v1 `semantic` output is normalized to `partial_semantic`.
- Deterministic confidence caps prevent weak semantic classifications from receiving full credit:
  confidence `< 0.6` caps credit at 0.60; `< 0.45` caps it at 0.30. Multiple independent,
  non-overlapping verified quotes raise requirement **confidence only** (capped at +0.06); canonical
  claim deduplication prevents double-counting coverage.
- `job_compatibility.requirement_coverage_breakdown` reports `required` and `preferred` buckets
  separately (totals, classification counts, coverage percent) alongside the combined weighted score.
- Content-based `evidence_tier` is derived from verified quote content, independent of section
  labels: `demonstrated` 1.0, `specific_limited` 0.7, `mention_only` 0.3, `none` 0. An LLM tier may
  conservatively downgrade non-concrete quotes but cannot promote a bare Skills list to
  demonstrated work. Concrete work in a collapsed single-section extraction keeps its
  demonstrated tier; no arbitrary hard cap is applied.
- Clarity starts from a neutral 100 with penalties only for observed long lines; presentation uses a
  neutral section signal when upstream extraction recognizes fewer than two headings, and ATS notes
  explicitly flag such extraction limits.

### Analysis fairness refinements (deterministic `2.1.0`)

- **Achievement bullets only for Impact and bullet consistency**: skill-list lines (e.g.
  `C • C++ • Java • Python`, `Tech stack: …`), label-only lines, and short noun phrases
  (`Teamwork`, `Multi-Tasking`) are excluded from the Impact denominator and from bullet-marker
  consistency. Prose with quantified outcomes or action verbs keeps full credit.
- **Numbered entry titles are structural, not achievement bullets**: lines like
  `1. Hexaware Technologies` are recorded as numbered entries (counted toward ATS structural
  signals) rather than polluting Impact or triggering a false "inconsistent bullet markers"
  alarm. Dates, patent IDs and award placements in such titles are not treated as metrics; only
  numbered lines that begin with an action verb are treated as achievement bullets.
- **Impact excluded when no parseable achievement bullets exist**: if work/project content is
  present but only as numbered headings or prose, `impact` is marked inapplicable (`score: null`,
  excluded from weighting) with an explicit dimension note instead of being zeroed.
- **Token-boundary evidence quotes**: residual keyword alignment selects evidence quotes using
  word-boundary keyword matching, so `ai` never quotes `gmail.com` or `Chennai`.
- **Skill-list JD decomposition**: comma-separated requirement lines with multiple technical
  terms are split into individual requirements (preserving required/preferred type), so a single
  line listing Python, SQL, REST APIs, Git, etc. cannot be satisfied by a subset of those skills.
  Prose sentences remain intact.
- Dimension notes set by deterministic evaluators are preserved in the final report; Groq JSON-mode
  calls use `max_tokens=4096` to reduce truncation with finer-grained requirements.

## Semantic classification and safeguards

- One Groq call per uncached evaluation, in `response_format={"type": "json_object"}` with
  `temperature=0.1`. Strict Pydantic `Llm*` models use `extra="forbid"` and contain **no score
  fields**.
- Resume and JD text are wrapped in delimited, sanitized untrusted data blocks; delimiter
  injection is neutralized and the system prompt explicitly instructs the model to ignore
  instructions embedded in document text.
- Requirement classifications are `explicit`, `strong_semantic`, `partial_semantic`, or
  `not_detected` (`semantic` remains accepted for historical v1 reports and is normalized to
  `partial_semantic`). Gap types are `missing_keyword`, `missing_evidence`, `genuine_gap`, or `none`.
- All LLM evidence quotes are verified verbatim against the source extraction via `EvidenceIndex`;
  unverified quotes are dropped, unsupported `explicit` claims are downgraded to `not_detected`,
  semantic claims without a verified quote are downgraded to `not_detected`, and quote claims
  prevent double-counting.
- Timeouts, retries (including HTTP 429 `retry-after`), transport errors, malformed JSON, and
  schema violations are handled gracefully: deterministic checks still run, confidence is reduced,
  and a warning is included in the report. Degraded reports have `cacheable: false` so a retry can
  recover semantic classification instead of reusing the degraded result.
- API calls, token usage, model, and latency are recorded in `report.usage` and structured logs.

## Configuration

Configure in `backend/.env` (server-side only; never expose in the frontend):

| Variable | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | empty | Groq key; when absent, semantic classification is skipped with reduced confidence |
| `GROQ_MODEL` | `qwen/qwen3.8-27b` | Groq chat completions model |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | Groq API base URL |
| `GROQ_TIMEOUT_SECONDS` | `20` | Per-request HTTP timeout |
| `GROQ_MAX_RETRIES` | `2` | Retries for timeouts / 429 / 5xx |
| `ANALYSIS_RUBRIC_VERSION` | `1.1.0` | Version string stored with every report |
| `ANALYSIS_PROMPT_VERSION` | `2.0.0` | Versioned prompt key (`1.0.0` legacy, `2.0.0` current) |
| `ANALYSIS_CACHE_ENABLED` | `true` | Enable exact-input report reuse |
| `MAX_EVALUATION_INPUT_CHARS` | `120000` | Bound on untrusted text sent to Groq |
| `EVALUATION_WEIGHTS_JSON` | empty | Optional JSON weight overrides |

## API endpoints

All endpoints are nested under `/api/v1/resumes/{document_id}/analyses` and reuse the existing
error envelope, `get_optional_user`, and `X-Guest-Token` ownership checks.

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/api/v1/resumes/{document_id}/analyses` | Evaluate a completed document; body is optional `EvaluationRequest` |
| `GET` | `/api/v1/resumes/{document_id}/analyses/latest` | Latest stored report |
| `GET` | `/api/v1/resumes/{document_id}/analyses` | Report history (`limit` 1–100, `offset` >= 0), newest first |
| `GET` | `/api/v1/resumes/{document_id}/analyses/{analysis_id}` | One report scoped to its document |

`EvaluationRequest` accepts `job_description`, `target_role`, `company_name`, `experience_level`,
`additional_context`, and `use_stored_job_context` (default `true`). Explicit fields override the
job context stored during upload; unknown fields are rejected with `validation_error`.

Guests must supply the `X-Guest-Token` returned by upload. Analyses cascade-delete with their
document and never create permanent user records.

## Persistence and caching

`resume_analyses` (migrations `0002_resume_analyses` and `0003_analysis_cacheable`) stores the full
structured JSON report, three independent dimension scores, status, input hash, versions, model,
`cacheable` flag, and timestamps. The foreign key to `resume_documents.id` has
`ON DELETE CASCADE`; all document access is authorized in the service layer before reading or
writing analyses.

The cache key hashes the integration payload, resolved evaluation context, rubric weights,
versions, and model. Repeated identical requests return `cached: true` with the same
`analysis_id` without invoking Groq or inserting a duplicate row. Changing the JD, context,
weights, or prompt version produces a new evaluation while preserving history. Degraded reports
(`semantic_valid: false`) are stored for history but marked `cacheable: false` and excluded from
cache lookup (`find_cached`), so a subsequent identical request retries semantic classification.

## Error codes

| Status | Code | Meaning |
| --- | --- | --- |
| 404 | `not_found` | Unknown document/analysis or caller is not the owner |
| 422 | `validation_error` | Invalid request fields |
| 422 | `insufficient_input` | Too little extracted text and no scanned/empty warning |
| 503 | `evaluation_unavailable` | Invalid rubric configuration or evaluation service failure |
| 502 | `ai_response_error` | Malformed or schema-invalid Groq response (degrades deterministically) |
| 503 | `ai_provider_error` | Groq transport / rate-limit failure (degrades deterministically) |

## Tests and checks

From `backend/`:

```bash
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run alembic heads
```

The test suite covers fixed-resume/JD fixture regression assertions (exact deterministic scores,
expected classifications and verbatim evidence), v2 coverage/tier/semantic-credit behavior,
Python-in-Experience vs Skills-only vs both vs collapsed-extraction cases, quote verification and
hallucination downgrades, prompt-injection neutralization, Groq client retries/usage/validation
with `httpx.MockTransport`, guest and authenticated API flows, cache hits, degraded-report retry,
ownership enforcement, cascade deletion, and graceful degradation without `GROQ_API_KEY`.

## Limitations

- Visual layout, typography, graphic design, and actual PDF rendering are not evaluated; only
  extracted text and structural cues are available.
- ATS Compatibility is a text parseability simulation, not a vendor ATS score. Recognition of
  parseable cues does not establish that any specific vendor ATS can interpret the original file.
- Upstream extraction quality bounds the evaluation: when PDF section recognition collapses
  headings into one block, heading-based completeness and section scores under-report content that
  may exist in the original document. These cases are flagged in the report notes.
- Skill and seniority matching are conservative evidence checks based on the supplied text; they
  cannot verify the truth of claims or infer unstated abilities.
- Semantic classification requires `GROQ_API_KEY`; without it or when Groq is unavailable,
  evaluations remain deterministic with lower confidence, an explicit warning, and
  `cacheable: false`.
