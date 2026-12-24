import { describe, expect, it } from "vitest"
import { setPendingResumeFile, takePendingResumeFile } from "../pendingFile"

describe("pending resume handoff", () => {
  it("starts empty", () => {
    expect(takePendingResumeFile()).toBeNull()
  })

  it("hands a dropped file over exactly once", () => {
    const file = new File(["%PDF-1.4"], "resume.pdf", { type: "application/pdf" })
    setPendingResumeFile(file)
    expect(takePendingResumeFile()).toBe(file)
    expect(takePendingResumeFile()).toBeNull()
  })

  it("keeps only the most recent file", () => {
    const first = new File(["a"], "first.docx")
    const second = new File(["b"], "second.pdf")
    setPendingResumeFile(first)
    setPendingResumeFile(second)
    expect(takePendingResumeFile()).toBe(second)
    expect(takePendingResumeFile()).toBeNull()
  })
})
