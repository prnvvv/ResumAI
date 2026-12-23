export type ProcessingStatus =
  | "pending"
  | "validating"
  | "storing"
  | "parsing"
  | "normalizing"
  | "completed"
  | "failed"

export type JobContext = {
  job_description: string | null
  target_role: string | null
  company_name: string | null
  experience_level: string | null
  additional_context: string | null
}

export type FileMetadata = {
  filename: string
  format: "pdf" | "docx"
  mime_type: string
  size_bytes: number
  page_count: number | null
  checksum: string
}

export type ExtractedPage = {
  page_number: number
  text: string
}

export type SectionEntry = Record<string, unknown>

export type SectionSubsection = {
  title: string
  items: string[]
}

export type ExtractedSection = {
  heading: string
  content: string
  page_number: number | null
  canonical_name?: string
  entries?: SectionEntry[]
  subsections?: SectionSubsection[]
  raw_text?: string
  page_start?: number | null
  page_end?: number | null
  detection_method?: string
  confidence?: number
}

export type ExtractedUnclassifiedContent = {
  raw_text: string
  page_number: number | null
  reason: string
}

export type ExtractedTable = {
  page_number: number | null
  rows: string[][]
}

export type Extraction = {
  raw_text: string
  pages: ExtractedPage[]
  sections: ExtractedSection[]
  tables: ExtractedTable[]
  unclassified_content?: ExtractedUnclassifiedContent[]
}

export type ExtractionMetadata = {
  warnings: string[]
  extraction_method: string | null
  processing_time_ms: number | null
  detected_sections?: string[]
  missing_common_sections?: string[]
  candidate_headings?: string[]
}

export type UnclassifiedContent = ExtractedUnclassifiedContent

export type ResumeDocument = {
  document_id: string
  status: ProcessingStatus
  progress_stage: string
  file: FileMetadata
  extraction: Extraction
  job_context: JobContext
  metadata: ExtractionMetadata
  created_at: string
  updated_at: string
  deduplicated: boolean
  guest_access_token?: string | null
}

export type ResumeListItem = {
  document_id: string
  filename: string
  format: "pdf" | "docx"
  mime_type: string
  size_bytes: number
  page_count: number | null
  checksum: string
  status: ProcessingStatus
  progress_stage: string
  target_role: string | null
  company_name: string | null
  created_at: string
  updated_at: string
}

export type ResumeListResponse = {
  items: ResumeListItem[]
  total: number
}

export type IngestionErrorEnvelope = {
  error?: {
    code?: string
    message?: string
    details?: Record<string, unknown>
    request_id?: string
  }
}

export type JobContextInput = {
  job_description: string
  target_role: string
  company_name: string
  experience_level: string
  additional_context: string
}

export type UploadResult = {
  document: ResumeDocument
  guestToken: string | null
}
