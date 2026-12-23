import { beforeEach, describe, expect, it } from "vitest"
import {
  clearGuestSession,
  loadGuestSession,
  saveGuestSession,
} from "@/lib/ingestion/session"

describe("guest session storage", () => {
  beforeEach(() => {
    window.sessionStorage.clear()
  })

  it("stores the guest token and document id in sessionStorage only", () => {
    saveGuestSession({ documentId: "doc-1", guestToken: "token-1" })
    expect(loadGuestSession()).toEqual({ documentId: "doc-1", guestToken: "token-1" })
    expect(window.localStorage.length).toBe(0)
  })

  it("clears the stored session", () => {
    saveGuestSession({ documentId: "doc-1", guestToken: "token-1" })
    clearGuestSession()
    expect(loadGuestSession()).toBeNull()
  })

  it("ignores malformed stored data", () => {
    window.sessionStorage.setItem("resumai.guestUpload.v1", "not-json")
    expect(loadGuestSession()).toBeNull()
  })
})
