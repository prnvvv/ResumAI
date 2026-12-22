export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024
export const MAX_JOB_DESCRIPTION_CHARS = 50_000
export const MAX_ADDITIONAL_CONTEXT_CHARS = 5_000
export const MAX_ROLE_CHARS = 200
export const MAX_COMPANY_CHARS = 200

export const EXPERIENCE_LEVELS = [
  { value: "", label: "Not specified" },
  { value: "student", label: "Student" },
  { value: "fresher", label: "Fresher" },
  { value: "entry-level", label: "Entry Level" },
  { value: "mid-level", label: "Mid Level" },
  { value: "senior-level", label: "Senior Level" },
  { value: "other", label: "Other" },
] as const

export function experienceLevelLabel(value: string): string {
  return EXPERIENCE_LEVELS.find((level) => level.value === value)?.label ?? value
}

export type FileValidationResult =
  | { ok: true }
  | { ok: false; code: string; message: string }

function extensionOf(name: string): string {
  const dot = name.lastIndexOf(".")
  if (dot <= 0 || dot === name.length - 1) return ""
  return name.slice(dot + 1).toLowerCase()
}

export function validateResumeFile(file: File): FileValidationResult {
  const extension = extensionOf(file.name)

  if (extension === "doc") {
    return {
      ok: false,
      code: "legacy_doc_unsupported",
      message:
        "Legacy .doc files aren't supported. Export your resume as PDF or DOCX and upload again.",
    }
  }
  if (extension !== "pdf" && extension !== "docx") {
    return {
      ok: false,
      code: "unsupported_extension",
      message: "Upload a PDF or DOCX resume. Other file types aren't accepted.",
    }
  }
  if (file.size === 0) {
    return {
      ok: false,
      code: "empty_file",
      message: "This file is empty. Choose a resume that has content.",
    }
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return {
      ok: false,
      code: "file_too_large",
      message: "This file is larger than 10 MB. Compress it or upload a smaller PDF or DOCX.",
    }
  }
  return { ok: true }
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date)
}

export function warningMessage(warning: string): string {
  switch (warning) {
    case "scanned_pdf_no_extractable_text":
      return "We couldn't find selectable text in this PDF. It may be a scanned image, so text extraction came back empty."
    case "empty_document":
      return "This document didn't contain any extractable text."
    case "empty_pages_present":
      return "Some pages in this PDF had no extractable text."
    case "docx_no_paragraphs":
      return "This DOCX contained tables but no paragraphs."
    case "text_truncated":
      return "The extracted text was long and has been truncated."
    default:
      return warning
  }
}
