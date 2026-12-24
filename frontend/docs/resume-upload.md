# Resume Upload & Ingestion Frontend

Guest-first resume upload and ingestion experience for ResumAI, backed by the real FastAPI
`/api/v1/resumes` endpoints.

## Route

- Upload page: **`/upload`** (rendered by `src/pages/upload/UploadPage.tsx`).
- No login is required and the page never redirects to `/auth/*`.
- Landing-page integration: the landing nav links are **"Log in / Sign up"** → `/auth/signup`
  (default signup) and **"Try it out"** → `/upload` for direct guest access. `/auth` itself also
  redirects to `/auth/signup`; the signup page has an **"Already have an account"** button that
  routes to `/auth/login`.
- Authenticated users are detected through the existing `useAuthSession` hook and get private
  history (list, view, delete) in a modal opened from the header **History** button. Guests get the
  same ingestion workflow but their upload is temporary (24 hours on the backend) and the result is
  kept only in this browser session via `sessionStorage`, authorized by the backend-issued
  `X-Guest-Token`.

## Layout

- **Single-page desktop frame** at `>=1024px`: full-height `100dvh`, no page scroll; cards/panels
  scroll internally when needed.
- **Before upload**: left card holds the drag-and-drop zone, selected file, upload progress and
  submit action; right card holds the optional opportunity questions (Step 2). No preview is shown
  before upload/processing.
- **After upload/processing**: the workspace swaps to results — left panel shows the uploaded-resume
  preview served from private storage; right panel shows document metadata, submitted answers,
  extracted sections, pages, tables and raw text.
- **Mobile/tablet (`<1024px`)**: natural vertical page scroll with no horizontal overflow.
- **New upload** resets the file, optional fields, guest session and result back to the split
  upload/questions view. **Delete** removes the displayed document (authenticated or guest).

## Structure

```
src/
├── pages/upload/UploadPage.tsx          # Layout + workflow orchestration
├── components/upload/
│   ├── Dropzone.tsx                     # Drag & drop + browse files
│   ├── JobContextFields.tsx             # Optional opportunity fields
│   ├── FilePreview.tsx                  # PDF iframe / sanitized DOCX preview
│   ├── UploadResult.tsx                 # Metadata, optional answers, warnings, pages, sections, text
│   ├── UploadHistory.tsx                # Authenticated history list
│   └── icons.tsx
├── lib/ingestion/
│   ├── api.ts                           # Real HTTP calls (fetch + XHR upload)
│   ├── types.ts                         # Backend request/response contracts
│   ├── validation.ts                    # Client-side usability validation + formatting
│   ├── preview.ts                       # Lazy mammoth DOCX -> sanitized HTML
│   ├── session.ts                       # Current-session guest reference storage
│   └── __tests__/                       # Vitest unit tests
└── styles/upload/upload.css             # Upload-only styles scoped under .upload-page
```

## Backend integration

Base URL comes from `VITE_API_BASE_URL` (default `http://localhost:8000`).

| Operation | Endpoint | Auth |
|---|---|---|
| Upload resume | `POST /api/v1/resumes/upload` (multipart `file` + optional `target_role`, `company_name`, `experience_level`, `job_description`, `additional_context`) | none (guest) or Bearer |
| Retrieve parsed resume | `GET /api/v1/resumes/{id}` | Bearer owner or `X-Guest-Token` |
| Retrieve status | `GET /api/v1/resumes/{id}/status` | Bearer owner or `X-Guest-Token` |
| Preview original | `GET /api/v1/resumes/{id}/preview` | Bearer owner or `X-Guest-Token` |
| Delete | `DELETE /api/v1/resumes/{id}` | Bearer owner or `X-Guest-Token` |
| History list | `GET /api/v1/resumes` | Bearer only |

- Upload uses `XMLHttpRequest` only to report real byte upload progress; the browser sets the
  multipart boundary (no manual `Content-Type` header).
- Backend ingestion is synchronous: the upload response itself returns the completed normalized
  document (or a safe error envelope). No fake timers or simulated stages are used.
- After success the UI swaps to the result view: backend-served preview on the left; submitted
  optional job answers, document metadata, warnings, extracted pages, detected sections, tables,
  and raw extracted text on the right.
- Client validation mirrors the backend limits (10 MB, PDF/DOCX, `.doc` rejected) but the backend
  remains authoritative.

## Supported formats

- PDF (`.pdf`, `application/pdf`) — previewed in an iframe.
- DOCX (`.docx`) — previewed by converting to sanitized HTML with `mammoth` (attributes, links,
  images, styles, and scripts are stripped). This is a structured preview, not a pixel-perfect Word
  rendering.
- Legacy `.doc` is rejected with a clear message; export to PDF/DOCX first.

## Environment variables

See `frontend/.env.example`:

```env
VITE_API_BASE_URL=http://localhost:8000
VITE_SUPABASE_URL=
VITE_SUPABASE_ANON_KEY=
```

Never commit `frontend/.env`; only public/publishable Supabase values belong in `VITE_*` vars.

## Running locally

Backend:

```bash
cd backend
cp .env.example .env
uv sync --all-extras --dev
uv run alembic upgrade head   # if the local DB was created by auto_create_tables, run `uv run alembic stamp head` once
uv run uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173/upload`. The backend terminal prints structured ingestion logs
(`api.request_started/completed`, `upload_received`, `validation_completed`, `document_received`,
`storage_started/completed`, `parser_selected`, `parsing_started/completed`,
`normalization_completed`, `completed`) with status codes, document IDs, formats, and durations —
never resume contents or tokens.

## Verification

```bash
cd frontend
npm run lint
npx tsc --noEmit -p tsconfig.app.json
npm test
npm run build
```

Manual end-to-end check:

1. Start backend and frontend as above.
2. Open `/upload` in a private window (logged out).
3. Select or drop a real PDF/DOCX, optionally fill the opportunity fields. No preview appears yet.
4. Click **Upload and extract**.
5. Watch the backend terminal log the request, parser, and completion; confirm the result view
   shows the uploaded-document preview on the left and the submitted answers plus extracted
   sections/pages/text and warnings on the right.
6. Click **New upload** to return to the upload/questions view; for signed-in users, open
   **History** in the header to view, open or delete previous uploads.
7. Refresh the page: the guest result is restored for this session via the stored guest token.
8. Try `.doc`, `.txt`, empty, or >10 MB files to verify validation errors.

## Known limitations

- Guest session restore uses `sessionStorage`: closing the tab/session or clearing storage drops the
  reference, and backend cleanup still deletes guest uploads after 24 hours.
- DOCX preview is a sanitized structural rendering, not a faithful page-layout preview; page count is
  not available for DOCX.
- No AI analysis, ATS scoring, recommendations, dashboard, or LaTeX features are part of this page.
- Live Supabase login is only exercised when valid Supabase env values are configured; guest upload
  works without them.
