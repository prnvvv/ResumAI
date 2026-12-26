import { useCallback, useEffect, useRef, useState, type FormEvent } from "react"
import "@/styles/upload/upload.css"
import { Dropzone } from "@/components/upload/Dropzone"
import { FilePreview, type PreviewSource } from "@/components/upload/FilePreview"
import { JobContextFields } from "@/components/upload/JobContextFields"
import { UploadHistory } from "@/components/upload/UploadHistory"
import { UploadResult } from "@/components/upload/UploadResult"
import {
  AlertIcon,
  FileIcon,
  ShieldIcon,
  SpinnerIcon,
  TrashIcon,
  UploadIcon,
  XIcon,
} from "@/components/upload/icons"
import {
  ApiError,
  deleteResume,
  fetchResumePreview,
  getResume,
  listResumes,
  uploadResume,
  type AuthContext,
} from "@/lib/ingestion/api"
import { renderDocxPreview } from "@/lib/ingestion/preview"
import {
  clearGuestSession,
  loadGuestSession,
  saveGuestSession,
} from "@/lib/ingestion/session"
import type {
  JobContextInput,
  ResumeDocument,
  ResumeListItem,
  UploadResult as UploadOutcome,
} from "@/lib/ingestion/types"
import { formatBytes, validateResumeFile } from "@/lib/ingestion/validation"
import { useAuthSession } from "@/lib/supabase/useAuthSession"
import { takePendingResumeFile } from "@/components/landing/pendingFile"

const EMPTY_CONTEXT: JobContextInput = {
  job_description: "",
  target_role: "",
  company_name: "",
  experience_level: "",
  additional_context: "",
}

type ValidationError = {
  code: string
  message: string
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback
}

function isPdfFile(file: File): boolean {
  return file.name.toLowerCase().endsWith(".pdf")
}

export default function UploadPage() {
  const { session, user, loading: sessionLoading } = useAuthSession()
  const accessToken = session?.access_token ?? null
  const isAuthenticated = Boolean(session && user)

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [validationError, setValidationError] = useState<ValidationError | null>(null)
  const [jobContext, setJobContext] = useState<JobContextInput>(EMPTY_CONTEXT)

  const [previewSource, setPreviewSource] = useState<PreviewSource | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState<string | null>(null)

  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [result, setResult] = useState<UploadOutcome | null>(null)
  const [guestToken, setGuestToken] = useState<string | null>(null)
  const [activeDocument, setActiveDocument] = useState<ResumeDocument | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  const [history, setHistory] = useState<ResumeListItem[]>([])
  const [historyLoading, setHistoryLoading] = useState(false)
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [historyBusyId, setHistoryBusyId] = useState<string | null>(null)
  const [historyOpen, setHistoryOpen] = useState(false)

  const objectUrlRef = useRef<string | null>(null)
  const previewGeneration = useRef(0)
  const uploadAbortRef = useRef<AbortController | null>(null)
  const historyDialogRef = useRef<HTMLDialogElement>(null)

  const revokeObjectUrl = useCallback(() => {
    if (objectUrlRef.current) {
      URL.revokeObjectURL(objectUrlRef.current)
      objectUrlRef.current = null
    }
  }, [])

  const clearPreview = useCallback(() => {
    previewGeneration.current += 1
    revokeObjectUrl()
    setPreviewSource(null)
    setPreviewLoading(false)
    setPreviewError(null)
    return previewGeneration.current
  }, [revokeObjectUrl])

  useEffect(() => {
    return () => {
      revokeObjectUrl()
      uploadAbortRef.current?.abort()
    }
  }, [revokeObjectUrl])

  useEffect(() => {
    document.title = "Upload resume · ResumAI"
  }, [])

  const loadStoredPreview = useCallback(
    async (
      documentId: string,
      document: { filename: string; format: "pdf" | "docx"; mime_type: string },
      context: AuthContext,
    ) => {
      const generation = clearPreview()
      setPreviewLoading(true)
      try {
        const blob = await fetchResumePreview(documentId, context)
        if (previewGeneration.current !== generation) return
        if (document.format === "pdf") {
          const url = URL.createObjectURL(blob)
          objectUrlRef.current = url
          setPreviewSource({ kind: "pdf", url, filename: document.filename })
          setPreviewLoading(false)
          return
        }
        const file = new File([blob], document.filename, { type: document.mime_type })
        const html = await renderDocxPreview(file)
        if (previewGeneration.current !== generation) return
        setPreviewSource({ kind: "docx", html, filename: document.filename })
        setPreviewLoading(false)
      } catch (error) {
        if (previewGeneration.current !== generation) return
        setPreviewError(errorMessage(error, "Couldn't load the uploaded document preview."))
        setPreviewLoading(false)
      }
    },
    [clearPreview],
  )

  const loadHistory = useCallback(async (token: string, signal?: AbortSignal) => {
    setHistory([])
    setHistoryLoading(true)
    setHistoryError(null)
    try {
      const response = await listResumes(token, signal)
      if (signal?.aborted) return
      setHistory(response.items)
    } catch (error) {
      if (signal?.aborted) return
      setHistoryError(errorMessage(error, "Couldn't load your previous uploads."))
    } finally {
      if (!signal?.aborted) setHistoryLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!accessToken) return
    const controller = new AbortController()
    void loadHistory(accessToken, controller.signal)
    return () => controller.abort()
  }, [accessToken, loadHistory])

  // Restore this browser session's guest result after a refresh using the
  // backend-issued guest token (never the document id alone).
  useEffect(() => {
    const stored = loadGuestSession()
    if (!stored) return
    const controller = new AbortController()
    getResume(stored.documentId, { guestToken: stored.guestToken }, controller.signal)
      .then((documentRecord) => {
        if (controller.signal.aborted) return
        setResult({ document: documentRecord, guestToken: stored.guestToken })
        setGuestToken(stored.guestToken)
        setActiveDocument(null)
        void loadStoredPreview(
          documentRecord.document_id,
          documentRecord.file,
          { guestToken: stored.guestToken },
        )
      })
      .catch(() => {
        if (controller.signal.aborted) return
        clearGuestSession()
      })
    return () => controller.abort()
  }, [loadStoredPreview])

  useEffect(() => {
    if (!isAuthenticated || !historyOpen) return
    const dialog = historyDialogRef.current
    if (!dialog) return
    if (!dialog.open) dialog.showModal()
    return () => {
      if (dialog.open) dialog.close()
    }
  }, [isAuthenticated, historyOpen])

  const handleFile = (file: File) => {
    if (uploading) return
    const validation = validateResumeFile(file)
    if (!validation.ok) {
      setValidationError({ code: validation.code, message: validation.message })
      setSelectedFile(null)
      setResult(null)
      setGuestToken(null)
      setActiveDocument(null)
      clearGuestSession()
      clearPreview()
      return
    }
    setValidationError(null)
    setUploadError(null)
    setProgress(0)
    setResult(null)
    setGuestToken(null)
    setActiveDocument(null)
    clearGuestSession()
    clearPreview()
    setSelectedFile(file)
  }

  const handleFileRef = useRef(handleFile)

  // Consume a resume dropped on the landing page once this route mounts.
  useEffect(() => {
    const pending = takePendingResumeFile()
    if (pending) handleFileRef.current(pending)
  }, [])

  const handleRemoveFile = () => {
    if (uploading) return
    setSelectedFile(null)
    setValidationError(null)
    setUploadError(null)
  }

  const handleNewUpload = () => {
    if (uploading) return
    setSelectedFile(null)
    setValidationError(null)
    setUploadError(null)
    setProgress(0)
    setResult(null)
    setGuestToken(null)
    setActiveDocument(null)
    setJobContext(EMPTY_CONTEXT)
    clearGuestSession()
    clearPreview()
    setHistoryOpen(false)
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!selectedFile || uploading) return

    const controller = new AbortController()
    uploadAbortRef.current = controller
    setUploading(true)
    setProgress(0)
    setUploadError(null)
    setValidationError(null)
    setResult(null)
    setGuestToken(null)
    setActiveDocument(null)

    try {
      const outcome = await uploadResume({
        file: selectedFile,
        jobContext,
        auth: { accessToken },
        onProgress: setProgress,
        signal: controller.signal,
      })
      setResult(outcome)
      setGuestToken(outcome.guestToken)
      setProgress(100)
      if (outcome.guestToken) {
        saveGuestSession({
          documentId: outcome.document.document_id,
          guestToken: outcome.guestToken,
        })
      }
      void loadStoredPreview(outcome.document.document_id, outcome.document.file, {
        accessToken,
        guestToken: outcome.guestToken,
      })
      if (accessToken) void loadHistory(accessToken)
    } catch (error) {
      if (error instanceof ApiError && error.code === "aborted") {
        setUploadError("Upload cancelled. Nothing was saved.")
      } else {
        setUploadError(errorMessage(error, "Something went wrong while uploading. Please try again."))
      }
    } finally {
      setUploading(false)
      uploadAbortRef.current = null
    }
  }

  const handleCancelUpload = () => {
    uploadAbortRef.current?.abort()
  }

  const handleDelete = async (documentId: string, tokenOverride?: string | null) => {
    const confirmed = window.confirm(
      "Delete this resume upload? The stored file and extracted data will be removed permanently.",
    )
    if (!confirmed) return

    setDeletingId(documentId)
    setHistoryBusyId(documentId)
    const context: AuthContext = {
      accessToken,
      guestToken: tokenOverride ?? null,
    }
    try {
      await deleteResume(documentId, context)
      setHistory((previous) => previous.filter((item) => item.document_id !== documentId))
      if (result?.document.document_id === documentId) {
        setResult(null)
        setGuestToken(null)
        clearGuestSession()
        clearPreview()
      }
      if (activeDocument?.document_id === documentId) {
        setActiveDocument(null)
        clearPreview()
      }
    } catch (error) {
      const message = errorMessage(error, "The upload couldn't be deleted. Please try again.")
      if (result?.document.document_id === documentId || activeDocument?.document_id === documentId) {
        setUploadError(message)
      } else {
        setHistoryError(message)
      }
    } finally {
      setDeletingId(null)
      setHistoryBusyId(null)
    }
  }

  const handleViewHistoryItem = async (item: ResumeListItem) => {
    setHistoryError(null)
    setHistoryBusyId(item.document_id)
    try {
      const documentRecord = await getResume(item.document_id, { accessToken })
      setResult(null)
      setGuestToken(null)
      setActiveDocument(documentRecord)
      setHistoryOpen(false)
      void loadStoredPreview(documentRecord.document_id, documentRecord.file, { accessToken })
    } catch (error) {
      setHistoryError(errorMessage(error, "Couldn't open that upload."))
    } finally {
      setHistoryBusyId(null)
    }
  }

  const displayedDocument = result?.document ?? activeDocument
  const displayedIsGuest = Boolean(result) && !activeDocument && Boolean(guestToken)
  const canDeleteDisplayed = Boolean(displayedDocument) && (isAuthenticated || displayedIsGuest)
  const showResult = Boolean(displayedDocument)

  return (
    <div className={`upload-page${showResult ? " upload-page--result" : ""}`}>
      <a className="upload-skip" href="#upload-main">
        Skip to upload
      </a>

      <header className="upload-header">
        <div className="upload-container upload-header__inner">
          <a className="upload-brand" href="/">
            <span>ResumAI</span>
            <small>Upload</small>
          </a>
          <nav className="upload-nav" aria-label="Account">
            {sessionLoading ? (
              <span className="upload-nav__loading">Checking session…</span>
            ) : isAuthenticated ? (
              <>
                <span className="upload-nav__user" title={user?.email ?? undefined}>
                  {user?.email ?? "Signed in"}
                </span>
                <a className="upload-nav__link" href="/dashboard">
                  Dashboard
                </a>
                <button
                  type="button"
                  className="upload-nav__link upload-nav__button"
                  onClick={() => setHistoryOpen(true)}
                >
                  History
                </button>
              </>
            ) : (
              <>
                <a className="upload-nav__link" href="/auth/login">
                  Sign in
                </a>
                <a className="upload-nav__cta" href="/auth/signup">
                  Create account
                </a>
              </>
            )}
          </nav>
        </div>
      </header>

      <main className="upload-main" id="upload-main">
        <div className="upload-shell">
          {showResult && displayedDocument ? (
            <section className="upload-results" id="result" aria-labelledby="upload-result-title">
              <header className="upload-results__bar">
                <div className="upload-results__heading">
                  <p className="upload-result__kicker">
                    {displayedIsGuest ? "Guest extraction" : "Saved to your history"}
                  </p>
                  <h1 id="upload-result-title" className="upload-result__title">
                    {displayedDocument.deduplicated
                      ? "Already in your history"
                      : "Resume processed"}
                  </h1>
                </div>
                <div className="upload-result__actions">
                  <button
                    type="button"
                    className="upload-button upload-button--ghost"
                    onClick={handleNewUpload}
                  >
                    <UploadIcon className="upload-icon" />
                    <span>New upload</span>
                  </button>
                  {canDeleteDisplayed ? (
                    <button
                      type="button"
                      className="upload-button upload-button--danger"
                      onClick={() =>
                        handleDelete(
                          displayedDocument.document_id,
                          displayedIsGuest ? guestToken : null,
                        )
                      }
                      disabled={deletingId === displayedDocument.document_id}
                    >
                      <TrashIcon className="upload-icon" />
                      <span>
                        {deletingId === displayedDocument.document_id ? "Deleting…" : "Delete"}
                      </span>
                    </button>
                  ) : null}
                </div>
              </header>

              {displayedDocument.deduplicated ? (
                <p className="upload-notice upload-notice--info" role="status">
                  You already uploaded this exact file. We reused the existing document instead of
                  creating a duplicate.
                </p>
              ) : null}

              {displayedIsGuest ? (
                <p className="upload-notice upload-notice--info">
                  Guest uploads are temporary, stay in this browser session only, and are cleaned up
                  automatically after 24 hours. Sign in before uploading to keep private history.
                </p>
              ) : null}

              {uploadError ? (
                <div className="upload-notice upload-notice--error" role="alert">
                  <AlertIcon className="upload-icon" />
                  <div>
                    <strong>Action failed</strong>
                    <p>{uploadError}</p>
                  </div>
                </div>
              ) : null}

              <div className="upload-results__grid">
                <div className="upload-results__preview">
                  <FilePreview
                    source={previewSource}
                    loading={previewLoading}
                    error={previewError}
                    title="Uploaded resume preview"
                    subtitle="Served from private storage for this upload."
                    emptyHint="The uploaded document preview will appear here."
                  />
                </div>
                <div className="upload-results__side">
                  <UploadResult document={displayedDocument} />
                </div>
              </div>
            </section>
          ) : (
            <form className="upload-workspace" onSubmit={handleSubmit} noValidate>
              <section className="upload-card upload-card--upload" aria-labelledby="upload-title">
                <header className="upload-card__header">
                  <p className="upload-card__step">Resume upload · Step 1</p>
                  <h1 id="upload-title" className="upload-card__title">
                    Upload your resume
                  </h1>
                  <p className="upload-card__description">
                    Drag and drop one PDF or DOCX file, or browse from your device. No account
                    needed.
                  </p>
                </header>

                {validationError ? (
                  <div className="upload-notice upload-notice--error" role="alert">
                    <AlertIcon className="upload-icon" />
                    <div>
                      <strong>The file can&apos;t be uploaded</strong>
                      <p>{validationError.message}</p>
                    </div>
                  </div>
                ) : null}

                <Dropzone disabled={uploading} hasFile={Boolean(selectedFile)} onFile={handleFile} />

                {selectedFile ? (
                  <div className="upload-file">
                    <span className="upload-file__badge">
                      {isPdfFile(selectedFile) ? "PDF" : "DOCX"}
                    </span>
                    <div className="upload-file__info">
                      <p className="upload-file__name">{selectedFile.name}</p>
                      <p className="upload-file__meta">
                        {formatBytes(selectedFile.size)} · ready to upload
                      </p>
                    </div>
                    <button
                      type="button"
                      className="upload-file__remove"
                      onClick={handleRemoveFile}
                      disabled={uploading}
                      aria-label={`Remove ${selectedFile.name}`}
                    >
                      <XIcon className="upload-icon" />
                    </button>
                  </div>
                ) : null}

                {uploading ? (
                  <div className="upload-progress" role="status">
                    <div className="upload-progress__row">
                      <span className="upload-progress__label">
                        <SpinnerIcon className="upload-icon upload-spin" />
                        {progress >= 95
                          ? "Server is validating, parsing and normalizing…"
                          : `Uploading ${progress}%`}
                      </span>
                      <button
                        type="button"
                        className="upload-button upload-button--ghost upload-button--small"
                        onClick={handleCancelUpload}
                      >
                        Cancel
                      </button>
                    </div>
                    <div
                      className="upload-progress__track"
                      role="progressbar"
                      aria-label="Upload progress"
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={progress}
                    >
                      <div
                        className="upload-progress__bar"
                        style={{ transform: `scaleX(${Math.max(progress, 4) / 100})` }}
                      />
                    </div>
                  </div>
                ) : null}

                {uploadError ? (
                  <div className="upload-notice upload-notice--error" role="alert">
                    <AlertIcon className="upload-icon" />
                    <div>
                      <strong>Upload failed</strong>
                      <p>{uploadError}</p>
                    </div>
                  </div>
                ) : null}

                <div className="upload-submit">
                  <button
                    type="submit"
                    className="upload-button upload-button--primary"
                    disabled={!selectedFile || uploading}
                    aria-busy={uploading}
                  >
                    {uploading ? (
                      <SpinnerIcon className="upload-icon upload-spin" />
                    ) : (
                      <FileIcon className="upload-icon" />
                    )}
                    <span>{uploading ? "Processing resume…" : "Upload and extract"}</span>
                  </button>
                  <p className="upload-submit__hint">
                    <ShieldIcon className="upload-icon upload-icon--sm" />
                    Private by default. Stored under a randomized name in private storage; internal
                    paths are never shown.
                  </p>
                </div>
              </section>

              <section
                className="upload-card upload-card--context"
                aria-label="Optional job details"
              >
                <p className="upload-card__step">Step 2 · Optional</p>
                <JobContextFields values={jobContext} onChange={setJobContext} disabled={uploading} />
                <p className="upload-context__footnote">
                  <ShieldIcon className="upload-icon upload-icon--sm" />
                  <span>
                    Optional. These answers travel with your resume and appear beside the preview
                    once processing finishes.
                  </span>
                </p>
              </section>
            </form>
          )}
        </div>
      </main>

      {isAuthenticated && historyOpen ? (
        <dialog
          ref={historyDialogRef}
          className="upload-history-dialog"
          aria-labelledby="upload-history-title"
          onClose={() => setHistoryOpen(false)}
        >
          <div className="upload-history-dialog__body">
            <button
              type="button"
              className="upload-history-dialog__close"
              onClick={() => historyDialogRef.current?.close()}
              aria-label="Close upload history"
            >
              <XIcon className="upload-icon" />
            </button>
            <UploadHistory
              items={history}
              loading={historyLoading}
              error={historyError}
              busyId={historyBusyId}
              onView={handleViewHistoryItem}
              onPreview={handleViewHistoryItem}
              onDelete={(item) => handleDelete(item.document_id, null)}
            />
          </div>
        </dialog>
      ) : null}
    </div>
  )
}
