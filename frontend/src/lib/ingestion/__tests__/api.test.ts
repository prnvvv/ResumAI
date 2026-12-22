import { afterEach, describe, expect, it, vi } from "vitest"
import { getResume, uploadResume } from "@/lib/ingestion/api"
import type { JobContextInput, ResumeDocument } from "@/lib/ingestion/types"

const emptyContext: JobContextInput = {
  job_description: "",
  target_role: "",
  company_name: "",
  experience_level: "",
  additional_context: "",
}

class FakeXhr {
  static last: FakeXhr | null = null
  method = ""
  url = ""
  headers: Record<string, string> = {}
  body: FormData | null = null
  status = 201
  response = ""
  responseText = ""
  upload: { onprogress: ((event: ProgressEvent) => void) | null } = { onprogress: null }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  onabort: (() => void) | null = null

  constructor() {
    FakeXhr.last = this
  }

  open(method: string, url: string) {
    this.method = method
    this.url = url
  }

  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }

  send(body: FormData) {
    this.body = body
  }

  abort() {
    this.onabort?.()
  }
}

describe("uploadResume", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it("sends multipart form fields without manually setting Content-Type", async () => {
    vi.stubGlobal("XMLHttpRequest", FakeXhr)
    const document: ResumeDocument = {
      document_id: "doc-1",
      status: "completed",
      progress_stage: "completed",
      file: {
        filename: "resume.pdf",
        format: "pdf",
        mime_type: "application/pdf",
        size_bytes: 3,
        page_count: 1,
        checksum: "abc",
      },
      extraction: { raw_text: "Ada", pages: [], sections: [], tables: [] },
      job_context: {
        job_description: "Line one\nLine two",
        target_role: "Backend Engineer",
        company_name: "Acme",
        experience_level: "entry-level",
        additional_context: "Notes",
      },
      metadata: { warnings: [], extraction_method: "pymupdf", processing_time_ms: 12 },
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      deduplicated: false,
      guest_access_token: "guest-token",
    }
    const promise = uploadResume({
      file: new File(["abc"], "resume.pdf", { type: "application/pdf" }),
      jobContext: {
        job_description: "Line one\nLine two",
        target_role: " Backend Engineer ",
        company_name: "Acme",
        experience_level: "entry-level",
        additional_context: "Notes",
      },
      auth: {},
    })
    const xhr = FakeXhr.last
    expect(xhr).not.toBeNull()
    if (!xhr) return
    expect(xhr.url).toContain("/api/v1/resumes/upload")
    expect(xhr.method).toBe("POST")
    expect(xhr.headers["Content-Type"]).toBeUndefined()
    expect(xhr.headers.Authorization).toBeUndefined()
    expect(xhr.body?.get("target_role")).toBe("Backend Engineer")
    expect(xhr.body?.get("job_description")).toBe("Line one\nLine two")
    expect(xhr.body?.get("file")).toBeInstanceOf(File)
    xhr.response = JSON.stringify(document)
    xhr.onload?.()
    const result = await promise
    expect(result.document.document_id).toBe("doc-1")
    expect(result.guestToken).toBe("guest-token")
  })

  it("omits blank optional fields", async () => {
    vi.stubGlobal("XMLHttpRequest", FakeXhr)
    const promise = uploadResume({
      file: new File(["abc"], "resume.pdf"),
      jobContext: emptyContext,
      auth: {},
    })
    const xhr = FakeXhr.last
    if (!xhr) throw new Error("xhr missing")
    expect(xhr.body?.get("target_role")).toBeNull()
    expect(xhr.body?.get("job_description")).toBeNull()
    expect(Array.from(xhr.body?.keys() ?? [])).toEqual(["file"])
    xhr.response = JSON.stringify({ document_id: "doc-2", guest_access_token: null })
    xhr.onload?.()
    await promise
  })
})

describe("getResume auth headers", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it("sends X-Guest-Token for guest access", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ document_id: "doc-1" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    )
    vi.stubGlobal("fetch", fetchMock)
    await getResume("doc-1", { guestToken: "guest-token" })
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit
    expect((init.headers as Record<string, string>)["X-Guest-Token"]).toBe("guest-token")
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined()
  })
})
