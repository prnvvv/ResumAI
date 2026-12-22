import { describe, expect, it } from "vitest"
import {
  EXPERIENCE_LEVELS,
  MAX_UPLOAD_BYTES,
  formatBytes,
  validateResumeFile,
  warningMessage,
} from "@/lib/ingestion/validation"

function file(name: string, bytes: number[] = [1, 2, 3]) {
  return new File([new Uint8Array(bytes)], name)
}

describe("validateResumeFile", () => {
  it("accepts PDF and DOCX files", () => {
    expect(validateResumeFile(file("resume.pdf"))).toEqual({ ok: true })
    expect(validateResumeFile(file("Resume.DOCX"))).toEqual({ ok: true })
  })

  it("rejects legacy .doc with an explicit message", () => {
    const result = validateResumeFile(file("resume.doc"))
    expect(result).toMatchObject({ ok: false, code: "legacy_doc_unsupported" })
  })

  it("rejects unsupported extensions", () => {
    const result = validateResumeFile(file("resume.txt"))
    expect(result).toMatchObject({ ok: false, code: "unsupported_extension" })
  })

  it("rejects empty and oversized files", () => {
    expect(validateResumeFile(file("empty.pdf", []))).toMatchObject({
      ok: false,
      code: "empty_file",
    })
    const oversized = new File([new Uint8Array(MAX_UPLOAD_BYTES + 1)], "big.pdf")
    expect(validateResumeFile(oversized)).toMatchObject({
      ok: false,
      code: "file_too_large",
    })
  })
})

describe("formatting helpers", () => {
  it("formats byte sizes", () => {
    expect(formatBytes(512)).toBe("512 B")
    expect(formatBytes(2048)).toBe("2.0 KB")
  })

  it("maps backend warning codes", () => {
    expect(warningMessage("scanned_pdf_no_extractable_text")).toContain("scanned image")
    expect(warningMessage("unknown_warning")).toBe("unknown_warning")
  })

  it("exposes the expected experience levels", () => {
    expect(EXPERIENCE_LEVELS.map((level) => level.label)).toEqual([
      "Not specified",
      "Student",
      "Fresher",
      "Entry Level",
      "Mid Level",
      "Senior Level",
      "Other",
    ])
  })
})
