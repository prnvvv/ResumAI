import { API_BASE_URL } from "@/lib/ingestion/api"
import type {
  DuplicateResumeRequest,
  FieldErrors,
  InputHistoryListResponse,
  InputHistorySuggestion,
  RestoreVersionRequest,
  ResumeCreateRequest,
  ResumeDataResponse,
  ResumeListResponse,
  ResumeUpdateRequest,
  ResumeVersionDetail,
  ResumeVersionListResponse,
} from "./types"

type ErrorBody = {
  error?: {
    code?: string
    message?: string
    request_id?: string
    details?: unknown
  }
}

export type BuilderApiErrorOptions = {
  requestId?: string | null
  fields?: FieldErrors
  details?: Record<string, unknown> | null
}

export class BuilderApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null
  readonly fields: FieldErrors
  readonly details: Record<string, unknown> | null

  constructor(status: number, code: string, message: string, options: BuilderApiErrorOptions = {}) {
    super(message)
    this.name = "BuilderApiError"
    this.status = status
    this.code = code
    this.requestId = options.requestId ?? null
    this.fields = options.fields ?? {}
    this.details = options.details ?? null
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
}

/** Normalises backend field maps (`body.original_content...`) to plain dotted paths. */
export function normalizeFieldErrors(raw: unknown): FieldErrors {
  if (!isRecord(raw)) return {}
  const normalized: FieldErrors = {}
  for (const [rawKey, rawValue] of Object.entries(raw)) {
    const key = rawKey.replace(/^body\./, "")
    let message = "Invalid value."
    if (typeof rawValue === "string") {
      message = rawValue
    } else if (Array.isArray(rawValue) && typeof rawValue[0] === "string") {
      message = rawValue[0]
    }
    if (!(key in normalized)) normalized[key] = message
  }
  return normalized
}

function parseApiError(status: number, text: string): BuilderApiError {
  let body: ErrorBody = {}
  try {
    body = JSON.parse(text) as ErrorBody
  } catch {
    // Non-JSON responses from proxies or gateways; fall back to safe defaults.
  }
  const error = isRecord(body.error) ? body.error : {}
  const code = typeof error.code === "string" ? error.code : "request_failed"
  const message =
    typeof error.message === "string"
      ? error.message
      : status >= 500
        ? "The ResumAI service had a problem. Please try again."
        : "The request failed. Please try again."
  const details = isRecord(error.details) ? error.details : null
  const fields = details ? normalizeFieldErrors(details.fields) : {}
  return new BuilderApiError(status, code, message, {
    requestId: typeof error.request_id === "string" ? error.request_id : null,
    fields,
    details,
  })
}

export type ConflictDetails = {
  expectedRevision: number
  currentRevision: number
}

export function getConflictDetails(error: BuilderApiError): ConflictDetails | null {
  if (error.code !== "revision_conflict" || !error.details) return null
  const current = error.details.current_revision_number
  const expected = error.details.expected_revision_number
  if (typeof current !== "number") return null
  return {
    expectedRevision: typeof expected === "number" ? expected : current,
    currentRevision: current,
  }
}

type RequestOptions = {
  method?: string
  token: string
  body?: unknown
  signal?: AbortSignal
}

async function request<T>(path: string, options: RequestOptions): Promise<T> {
  const { method = "GET", token, body, signal } = options
  const headers: Record<string, string> = {
    Accept: "application/json",
    Authorization: `Bearer ${token}`,
  }
  let payload: string | undefined
  if (body !== undefined) {
    headers["Content-Type"] = "application/json"
    payload = JSON.stringify(body)
  }
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { method, headers, body: payload, signal })
  } catch (error) {
    if (signal?.aborted || (error instanceof DOMException && error.name === "AbortError")) {
      throw new BuilderApiError(0, "aborted", "Request cancelled.")
    }
    throw new BuilderApiError(
      0,
      "network_error",
      "Could not reach the ResumAI API. Check that the backend is running and try again.",
    )
  }
  if (response.status === 204) return undefined as T
  const text = await response.text()
  if (!response.ok) throw parseApiError(response.status, text)
  try {
    return JSON.parse(text) as T
  } catch {
    throw new BuilderApiError(
      response.status,
      "invalid_response",
      "The server returned an unexpected response.",
    )
  }
}

function resumePath(resumeId: string): string {
  return `/api/v1/resume-builder/resumes/${encodeURIComponent(resumeId)}`
}

export function createResume(
  token: string,
  payload: ResumeCreateRequest,
  signal?: AbortSignal,
): Promise<ResumeDataResponse> {
  return request<ResumeDataResponse>("/api/v1/resume-builder/resumes", {
    method: "POST",
    token,
    body: payload,
    signal,
  })
}

export function listResumes(
  token: string,
  options: { includeArchived?: boolean; limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<ResumeListResponse> {
  const params = new URLSearchParams()
  params.set("include_archived", String(Boolean(options.includeArchived)))
  params.set("limit", String(options.limit ?? 50))
  params.set("offset", String(options.offset ?? 0))
  return request<ResumeListResponse>(`/api/v1/resume-builder/resumes?${params.toString()}`, {
    method: "GET",
    token,
    signal,
  })
}

export function getResume(
  token: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<ResumeDataResponse> {
  return request<ResumeDataResponse>(resumePath(resumeId), { method: "GET", token, signal })
}

export function updateResume(
  token: string,
  resumeId: string,
  payload: ResumeUpdateRequest,
  signal?: AbortSignal,
): Promise<ResumeDataResponse> {
  return request<ResumeDataResponse>(resumePath(resumeId), {
    method: "PUT",
    token,
    body: payload,
    signal,
  })
}

export function archiveResume(
  token: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<ResumeDataResponse> {
  return request<ResumeDataResponse>(`${resumePath(resumeId)}?archive=true`, {
    method: "DELETE",
    token,
    signal,
  })
}

export function deleteResume(
  token: string,
  resumeId: string,
  signal?: AbortSignal,
): Promise<void> {
  return request<void>(`${resumePath(resumeId)}?archive=false`, {
    method: "DELETE",
    token,
    signal,
  })
}

export function duplicateResume(
  token: string,
  resumeId: string,
  payload: DuplicateResumeRequest = {},
  signal?: AbortSignal,
): Promise<ResumeDataResponse> {
  return request<ResumeDataResponse>(`${resumePath(resumeId)}/duplicate`, {
    method: "POST",
    token,
    body: payload,
    signal,
  })
}

export function listVersions(
  token: string,
  resumeId: string,
  options: { limit?: number; offset?: number } = {},
  signal?: AbortSignal,
): Promise<ResumeVersionListResponse> {
  const params = new URLSearchParams()
  params.set("limit", String(options.limit ?? 50))
  params.set("offset", String(options.offset ?? 0))
  return request<ResumeVersionListResponse>(
    `${resumePath(resumeId)}/versions?${params.toString()}`,
    { method: "GET", token, signal },
  )
}

export function getVersion(
  token: string,
  resumeId: string,
  versionId: string,
  signal?: AbortSignal,
): Promise<ResumeVersionDetail> {
  return request<ResumeVersionDetail>(
    `${resumePath(resumeId)}/versions/${encodeURIComponent(versionId)}`,
    { method: "GET", token, signal },
  )
}

export function restoreVersion(
  token: string,
  resumeId: string,
  versionId: string,
  payload: RestoreVersionRequest = {},
  signal?: AbortSignal,
): Promise<ResumeDataResponse> {
  return request<ResumeDataResponse>(
    `${resumePath(resumeId)}/restore/${encodeURIComponent(versionId)}`,
    { method: "POST", token, body: payload, signal },
  )
}

export function getInputHistory(
  token: string,
  fieldKey: string,
  signal?: AbortSignal,
): Promise<InputHistoryListResponse> {
  return request<InputHistoryListResponse>(
    `/api/v1/input-history/${encodeURIComponent(fieldKey)}`,
    { method: "GET", token, signal },
  )
}

export function saveInputHistory(
  token: string,
  fieldKey: string,
  value: string,
  signal?: AbortSignal,
): Promise<InputHistorySuggestion> {
  return request<InputHistorySuggestion>("/api/v1/input-history", {
    method: "POST",
    token,
    body: { field_key: fieldKey, value },
    signal,
  })
}

export function deleteInputHistory(
  token: string,
  historyId: string,
  signal?: AbortSignal,
): Promise<void> {
  return request<void>(`/api/v1/input-history/${encodeURIComponent(historyId)}`, {
    method: "DELETE",
    token,
    signal,
  })
}
