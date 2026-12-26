import { afterEach, describe, expect, it, vi } from "vitest"
import {
  BuilderApiError,
  archiveResume,
  createResume,
  deleteInputHistory,
  deleteResume,
  duplicateResume,
  getConflictDetails,
  getInputHistory,
  getResume,
  getVersion,
  listResumes,
  listVersions,
  normalizeFieldErrors,
  restoreVersion,
  saveInputHistory,
  updateResume,
} from "@/lib/builder/api"
import { toCreateRequest } from "@/lib/builder/draft"

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  })
}

function mockFetch(response: unknown) {
  const fetchMock = vi.fn(async () => {
    if (!(response instanceof Response)) throw response
    return response
  })
  vi.stubGlobal("fetch", fetchMock)
  return fetchMock
}

function lastCall(fetchMock: ReturnType<typeof vi.fn>) {
  const call = fetchMock.mock.calls.at(-1) as [string, RequestInit] | undefined
  if (!call) throw new Error("fetch was not called")
  const [url, init] = call
  const headers = init.headers as Record<string, string>
  return { url, init, headers }
}

describe("normalizeFieldErrors", () => {
  it("strips body prefixes and accepts string or array values", () => {
    expect(
      normalizeFieldErrors({
        "body.resume_name": "Required",
        "body.original_content.education.0.end_date": ["Bad date", "Extra"],
        intake_date: 123,
      }),
    ).toEqual({
      resume_name: "Required",
      "original_content.education.0.end_date": "Bad date",
      intake_date: "Invalid value.",
    })
  })

  it("returns an empty map for non-records", () => {
    expect(normalizeFieldErrors(null)).toEqual({})
    expect(normalizeFieldErrors(["x"])).toEqual({})
    expect(normalizeFieldErrors("x")).toEqual({})
  })
})

describe("getConflictDetails", () => {
  it("reads revision details from conflict errors only", () => {
    const conflict = new BuilderApiError(409, "revision_conflict", "Conflict", {
      details: { expected_revision_number: 2, current_revision_number: 5 },
    })
    expect(getConflictDetails(conflict)).toEqual({ expectedRevision: 2, currentRevision: 5 })
    expect(getConflictDetails(new BuilderApiError(409, "other", "x", { details: { current_revision_number: 5 } }))).toBeNull()
    expect(getConflictDetails(new BuilderApiError(409, "revision_conflict", "x", { details: { expected_revision_number: 2 } }))).toBeNull()
    expect(getConflictDetails(conflict)?.currentRevision).toBe(5)
  })
})

describe("resume API client", () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it("creates a resume with bearer auth and JSON body", async () => {
    const fetchMock = mockFetch(jsonResponse({ resume_id: "res-1", resume_name: "Backend resume" }, 201))
    const payload = toCreateRequest(" Backend resume ")
    const result = await createResume("token-123", payload)
    expect(result.resume_id).toBe("res-1")
    const { url, init, headers } = lastCall(fetchMock)
    expect(url).toMatch(/\/api\/v1\/resume-builder\/resumes$/)
    expect(init.method).toBe("POST")
    expect(headers.Authorization).toBe("Bearer token-123")
    expect(headers.Accept).toBe("application/json")
    expect(headers["Content-Type"]).toBe("application/json")
    expect(JSON.parse(String(init.body))).toMatchObject({
      resume_name: "Backend resume",
      status: "draft",
      instructions: [],
    })
    expect(payload.preferences).not.toBeUndefined()
  })

  it("lists resumes with query parameters", async () => {
    const fetchMock = mockFetch(jsonResponse({ items: [], total: 0 }))
    await listResumes("tok", { includeArchived: true, limit: 20, offset: 40 })
    const { url, init, headers } = lastCall(fetchMock)
    expect(url).toContain("/api/v1/resume-builder/resumes?")
    expect(url).toContain("include_archived=true")
    expect(url).toContain("limit=20")
    expect(url).toContain("offset=40")
    expect(init.method).toBe("GET")
    expect(init.body).toBeUndefined()
    expect(headers["Content-Type"]).toBeUndefined()
    expect(headers.Authorization).toBe("Bearer tok")
  })

  it("uses default list pagination", async () => {
    const fetchMock = mockFetch(jsonResponse({ items: [], total: 0 }))
    await listResumes("tok")
    const { url } = lastCall(fetchMock)
    expect(url).toContain("include_archived=false")
    expect(url).toContain("limit=50")
    expect(url).toContain("offset=0")
  })

  it("encodes resume ids in single-resource paths", async () => {
    const fetchMock = mockFetch(jsonResponse({ resume_id: "a/b" }))
    await getResume("tok", "a/b")
    expect(lastCall(fetchMock).url).toMatch(/\/api\/v1\/resume-builder\/resumes\/a%2Fb$/)
    expect(lastCall(fetchMock).init.method).toBe("GET")
  })

  it("updates and duplicates resumes", async () => {
    const fetchMock = mockFetch(jsonResponse({ resume_id: "res-1", revision_number: 2 }))
    await updateResume("tok", "res-1", {
      resume_name: "Updated",
      expected_revision_number: 1,
      create_version: true,
      change_summary: "Summary",
    })
    let call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/api\/v1\/resume-builder\/resumes\/res-1$/)
    expect(call.init.method).toBe("PUT")
    expect(JSON.parse(String(call.init.body))).toMatchObject({
      resume_name: "Updated",
      expected_revision_number: 1,
      create_version: true,
      change_summary: "Summary",
    })
    fetchMock.mockResolvedValueOnce(jsonResponse({ resume_id: "res-2" }))
    await duplicateResume("tok", "res-1", { resume_name: "Copy" })
    call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/resumes\/res-1\/duplicate$/)
    expect(call.init.method).toBe("POST")
    expect(JSON.parse(String(call.init.body))).toEqual({ resume_name: "Copy" })
  })

  it("archives and hard-deletes resumes", async () => {
    const fetchMock = mockFetch(jsonResponse({ resume_id: "res-1", status: "archived" }))
    await archiveResume("tok", "res-1")
    let call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/resumes\/res-1\?archive=true$/)
    expect(call.init.method).toBe("DELETE")

    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }))
    await expect(deleteResume("tok", "res-1")).resolves.toBeUndefined()
    call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/resumes\/res-1\?archive=false$/)
    expect(call.init.method).toBe("DELETE")
  })

  it("lists and fetches versions and restores snapshots", async () => {
    const fetchMock = mockFetch(jsonResponse({ items: [], total: 0 }))
    await listVersions("tok", "res-1", { limit: 10, offset: 5 })
    let call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/resumes\/res-1\/versions\?limit=10&offset=5$/)
    expect(call.init.method).toBe("GET")

    fetchMock.mockResolvedValueOnce(jsonResponse({ version_id: "v/1" }))
    await getVersion("tok", "res-1", "v/1")
    call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/resumes\/res-1\/versions\/v%2F1$/)
    expect(call.init.method).toBe("GET")

    fetchMock.mockResolvedValueOnce(jsonResponse({ resume_id: "res-1", revision_number: 8 }))
    await restoreVersion("tok", "res-1", "v-1", { expected_revision_number: 7 })
    call = lastCall(fetchMock)
    expect(call.url).toMatch(/\/resumes\/res-1\/restore\/v-1$/)
    expect(call.init.method).toBe("POST")
    expect(JSON.parse(String(call.init.body))).toEqual({ expected_revision_number: 7 })
  })

  it("supports input history endpoints", async () => {
    const fetchMock = mockFetch(jsonResponse({ field_key: "preferences.target_role", suggestions: [] }))
    await getInputHistory("tok", "preferences.target_role")
    expect(lastCall(fetchMock).url).toMatch(/\/api\/v1\/input-history\/preferences\.target_role$/)
    expect(lastCall(fetchMock).init.method).toBe("GET")

    fetchMock.mockResolvedValueOnce(jsonResponse({ id: "h1" }))
    await saveInputHistory("tok", "preferences.target_role", "Backend Engineer")
    expect(lastCall(fetchMock).url).toMatch(/\/api\/v1\/input-history$/)
    expect(lastCall(fetchMock).init.method).toBe("POST")
    expect(JSON.parse(String(lastCall(fetchMock).init.body))).toEqual({
      field_key: "preferences.target_role",
      value: "Backend Engineer",
    })

    fetchMock.mockResolvedValueOnce(new Response(null, { status: 204 }))
    await expect(deleteInputHistory("tok", "h/1")).resolves.toBeUndefined()
    expect(lastCall(fetchMock).url).toMatch(/\/api\/v1\/input-history\/h%2F1$/)
    expect(lastCall(fetchMock).init.method).toBe("DELETE")
  })

  it("parses structured API errors with fields and details", async () => {
    const fetchMock = mockFetch(
      jsonResponse(
        {
          error: {
            code: "revision_conflict",
            message: "Revision is stale.",
            request_id: "req-1",
            details: {
              expected_revision_number: 1,
              current_revision_number: 4,
              fields: { "body.resume_name": "Required" },
            },
          },
        },
        409,
      ),
    )
    const failure = await updateResume("tok", "res-1", { resume_name: "" }).catch((error: unknown) => error)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(failure).toBeInstanceOf(BuilderApiError)
    const apiError = failure as BuilderApiError
    expect(apiError.status).toBe(409)
    expect(apiError.code).toBe("revision_conflict")
    expect(apiError.message).toBe("Revision is stale.")
    expect(apiError.requestId).toBe("req-1")
    expect(apiError.fields).toEqual({ resume_name: "Required" })
    expect(getConflictDetails(apiError)).toEqual({ expectedRevision: 1, currentRevision: 4 })
  })

  it("falls back safely for non-json errors", async () => {
    mockFetch(new Response("gateway down", { status: 502 }))
    const failure = (await listResumes("tok").catch((error: unknown) => error)) as BuilderApiError
    expect(failure).toBeInstanceOf(BuilderApiError)
    expect(failure.code).toBe("request_failed")
    expect(failure.message).toContain("problem")

    mockFetch(new Response("not allowed", { status: 403 }))
    const clientFailure = (await listResumes("tok").catch((error: unknown) => error)) as BuilderApiError
    expect(clientFailure.message).toBe("The request failed. Please try again.")
  })

  it("reports network failures and invalid success payloads", async () => {
    mockFetch(new TypeError("Failed to fetch"))
    const failure = (await getResume("tok", "res-1").catch((error: unknown) => error)) as BuilderApiError
    expect(failure.code).toBe("network_error")
    expect(failure.status).toBe(0)

    mockFetch(new Response("not json", { status: 200 }))
    const invalid = (await getResume("tok", "res-1").catch((error: unknown) => error)) as BuilderApiError
    expect(invalid.code).toBe("invalid_response")
    expect(invalid.status).toBe(200)
  })

  it("maps aborts to an aborted error", async () => {
    const controller = new AbortController()
    controller.abort()
    mockFetch(new DOMException("Aborted", "AbortError"))
    const failure = (await getResume("tok", "res-1", controller.signal).catch((error: unknown) => error)) as BuilderApiError
    expect(failure.code).toBe("aborted")
    expect(failure.message).toBe("Request cancelled.")
  })
})
