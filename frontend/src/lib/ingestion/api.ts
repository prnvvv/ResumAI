import type {
  IngestionErrorEnvelope,
  JobContextInput,
  ResumeDocument,
  ResumeListResponse,
  UploadResult,
} from "./types"

const configuredBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim()
export const API_BASE_URL = (configuredBase || "http://localhost:8000").replace(/\/+$/, "")

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null

  constructor(status: number, code: string, message: string, requestId: string | null = null) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.requestId = requestId
  }
}

export type AuthContext = {
  accessToken?: string | null
  guestToken?: string | null
}

function authHeaders(context: AuthContext): Record<string, string> {
  const headers: Record<string, string> = {}
  if (context.accessToken) headers.Authorization = `Bearer ${context.accessToken}`
  if (context.guestToken) headers["X-Guest-Token"] = context.guestToken
  return headers
}

function parseError(status: number, text: string): ApiError {
  let body: IngestionErrorEnvelope = {}
  try {
    body = JSON.parse(text) as IngestionErrorEnvelope
  } catch {
    // Non-JSON error body (proxy or network layer); fall back to safe defaults.
  }
  const code = body.error?.code ?? "request_failed"
  const message =
    body.error?.message ??
    (status === 0
      ? "Could not reach the ResumAI API. Check that the backend is running and try again."
      : "The request failed. Please try again.")
  return new ApiError(status, code, message, body.error?.request_id ?? null)
}

async function requestJson<T>(
  path: string,
  init: RequestInit,
  context: AuthContext = {},
): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...authHeaders(context),
        ...(init.headers ?? {}),
      },
    })
  } catch {
    throw new ApiError(
      0,
      "network_error",
      "Could not reach the ResumAI API. Check that the backend is running and try again.",
    )
  }
  if (!response.ok) {
    throw parseError(response.status, await response.text())
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export function listResumes(accessToken: string, signal?: AbortSignal): Promise<ResumeListResponse> {
  return requestJson<ResumeListResponse>(
    "/api/v1/resumes?limit=50",
    { method: "GET", signal },
    { accessToken },
  )
}

export function getResume(
  documentId: string,
  context: AuthContext,
  signal?: AbortSignal,
): Promise<ResumeDocument> {
  return requestJson<ResumeDocument>(
    `/api/v1/resumes/${encodeURIComponent(documentId)}`,
    { method: "GET", signal },
    context,
  )
}

export async function deleteResume(documentId: string, context: AuthContext): Promise<void> {
  await requestJson<void>(
    `/api/v1/resumes/${encodeURIComponent(documentId)}`,
    { method: "DELETE" },
    context,
  )
}

export async function fetchResumePreview(
  documentId: string,
  context: AuthContext,
): Promise<Blob> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}/api/v1/resumes/${encodeURIComponent(documentId)}/preview`, {
      method: "GET",
      headers: authHeaders(context),
    })
  } catch {
    throw new ApiError(
      0,
      "network_error",
      "Could not reach the ResumAI API to load the preview.",
    )
  }
  if (!response.ok) {
    throw parseError(response.status, await response.text())
  }
  return response.blob()
}

export type UploadResumeOptions = {
  file: File
  jobContext: JobContextInput
  auth: AuthContext
  onProgress?: (percent: number) => void
  signal?: AbortSignal
}

/**
 * Uploads the resume with XHR so the UI can show real upload progress.
 * The browser sets the multipart boundary; do not set Content-Type manually.
 */
export function uploadResume(options: UploadResumeOptions): Promise<UploadResult> {
  const { file, jobContext, auth, onProgress, signal } = options
  return new Promise<UploadResult>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open("POST", `${API_BASE_URL}/api/v1/resumes/upload`)
    xhr.responseType = "text"
    if (auth.accessToken) xhr.setRequestHeader("Authorization", `Bearer ${auth.accessToken}`)

    const abort = () => xhr.abort()
    signal?.addEventListener("abort", abort, { once: true })

    const cleanup = () => {
      signal?.removeEventListener("abort", abort)
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.min(99, Math.round((event.loaded / event.total) * 100)))
      }
    }
    xhr.onerror = () => {
      cleanup()
      reject(
        new ApiError(
          0,
          "network_error",
          "Could not reach the ResumAI API. Check that the backend is running and try again.",
        ),
      )
    }
    xhr.onabort = () => {
      cleanup()
      reject(new ApiError(0, "aborted", "Upload cancelled."))
    }
    xhr.onload = () => {
      cleanup()
      const text = typeof xhr.response === "string" ? xhr.response : xhr.responseText ?? ""
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const document = JSON.parse(text) as ResumeDocument
          onProgress?.(100)
          resolve({
            document,
            guestToken: document.guest_access_token ?? null,
          })
        } catch {
          reject(new ApiError(xhr.status, "invalid_response", "The server returned an unexpected response."))
        }
        return
      }
      reject(parseError(xhr.status, text))
    }

    const form = new FormData()
    form.append("file", file, file.name)
    const fields: Array<[keyof JobContextInput, string]> = [
      ["job_description", jobContext.job_description],
      ["target_role", jobContext.target_role],
      ["company_name", jobContext.company_name],
      ["experience_level", jobContext.experience_level],
      ["additional_context", jobContext.additional_context],
    ]
    for (const [key, value] of fields) {
      const trimmed = value.trim()
      if (trimmed) form.append(key, trimmed)
    }
    xhr.send(form)
  })
}
