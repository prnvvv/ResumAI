import { useState } from "react"
import type { ResumeDocument } from "@/lib/ingestion/types"
import {
  experienceLevelLabel,
  formatBytes,
  formatDate,
  warningMessage,
} from "@/lib/ingestion/validation"
import { AlertIcon, CheckIcon } from "./icons"

type UploadResultProps = {
  document: ResumeDocument
}

const STATUS_LABELS: Record<string, string> = {
  pending: "Pending",
  validating: "Validating",
  storing: "Storing",
  parsing: "Parsing",
  normalizing: "Structuring sections",
  completed: "Completed",
  failed: "Failed",
}

export function UploadResult({ document }: UploadResultProps) {
  const [openSection, setOpenSection] = useState<string | null>(null)
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle")
  const sections = document.extraction.sections
  const pages = document.extraction.pages
  const warnings = document.metadata.warnings
  const context = document.job_context
  const rawText = document.extraction.raw_text
  const hasJobAnswers = Boolean(
    context.target_role ||
      context.company_name ||
      context.experience_level ||
      context.job_description ||
      context.additional_context,
  )

  const handleCopyText = async () => {
    try {
      await navigator.clipboard.writeText(rawText)
      setCopyState("copied")
      window.setTimeout(() => setCopyState("idle"), 2000)
    } catch {
      setCopyState("failed")
    }
  }

  return (
    <div className="upload-result">
      {warnings.length > 0 ? (
        <div className="upload-notice upload-notice--warning" role="status">
          <AlertIcon className="upload-icon" />
          <div>
            <strong>Extraction finished with notes</strong>
            <ul className="upload-notice__list">
              {warnings.map((warning) => (
                <li key={warning}>{warningMessage(warning)}</li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}

      <dl className="upload-meta">
        <div className="upload-meta__wide">
          <dt>Document ID</dt>
          <dd className="upload-meta__mono">{document.document_id}</dd>
        </div>
        <div>
          <dt>File</dt>
          <dd>{document.file.filename}</dd>
        </div>
        <div>
          <dt>Format</dt>
          <dd>{document.file.format.toUpperCase()}</dd>
        </div>
        <div>
          <dt>Size</dt>
          <dd>{formatBytes(document.file.size_bytes)}</dd>
        </div>
        <div>
          <dt>Pages</dt>
          <dd>{document.file.page_count ?? "Not available for DOCX"}</dd>
        </div>
        <div>
          <dt>Status</dt>
          <dd>{STATUS_LABELS[document.status] ?? document.status}</dd>
        </div>
        <div>
          <dt>Characters</dt>
          <dd>{rawText.length.toLocaleString()}</dd>
        </div>
        <div>
          <dt>Processing time</dt>
          <dd>
            {document.metadata.processing_time_ms != null
              ? `${document.metadata.processing_time_ms} ms`
              : "Not reported"}
          </dd>
        </div>
        <div>
          <dt>Uploaded</dt>
          <dd>{formatDate(document.created_at)}</dd>
        </div>
      </dl>

      <section className="upload-result__questions" aria-labelledby="upload-answers-title">
        <h2 id="upload-answers-title" className="upload-result__subtitle">
          Your answers
        </h2>
        {hasJobAnswers ? (
          <dl className="upload-questions">
            {context.target_role ? (
              <div>
                <dt>Target Job Role</dt>
                <dd>{context.target_role}</dd>
              </div>
            ) : null}
            {context.company_name ? (
              <div>
                <dt>Company Name</dt>
                <dd>{context.company_name}</dd>
              </div>
            ) : null}
            {context.experience_level ? (
              <div>
                <dt>Experience Level</dt>
                <dd>{experienceLevelLabel(context.experience_level)}</dd>
              </div>
            ) : null}
            {context.job_description ? (
              <div className="upload-questions__wide">
                <dt>Job Description</dt>
                <dd className="upload-questions__answer">{context.job_description}</dd>
              </div>
            ) : null}
            {context.additional_context ? (
              <div className="upload-questions__wide">
                <dt>Additional Context</dt>
                <dd className="upload-questions__answer">{context.additional_context}</dd>
              </div>
            ) : null}
          </dl>
        ) : (
          <p className="upload-result__empty">
            No optional job details were provided for this upload.
          </p>
        )}
      </section>

      <section className="upload-result__sections" aria-labelledby="upload-sections-title">
        <h2 id="upload-sections-title" className="upload-result__subtitle">
          Detected sections
        </h2>
        {sections.length === 0 ? (
          <p className="upload-result__empty">
            No standard resume headings were detected. The raw extracted text is available below.
          </p>
        ) : (
          <ul className="upload-sections">
            {sections.map((section, index) => {
              const key = `${section.heading}-${index}`
              const isOpen = openSection === key
              const contentId = `section-content-${index}`
              return (
                <li key={key} className="upload-sections__item">
                  <button
                    type="button"
                    className="upload-sections__toggle"
                    aria-expanded={isOpen}
                    aria-controls={contentId}
                    onClick={() => setOpenSection(isOpen ? null : key)}
                  >
                    <span>{section.heading}</span>
                    <span className="upload-sections__meta">
                      {section.page_number ? `Page ${section.page_number}` : "Document"}
                      <span aria-hidden="true">{isOpen ? "−" : "+"}</span>
                    </span>
                  </button>
                  {isOpen ? (
                    <p className="upload-sections__content" id={contentId}>
                      {section.content || "No content under this heading."}
                    </p>
                  ) : null}
                </li>
              )
            })}
          </ul>
        )}
      </section>

      {pages.length > 0 ? (
        <section className="upload-result__sections" aria-labelledby="upload-pages-title">
          <h2 id="upload-pages-title" className="upload-result__subtitle">
            Extracted pages ({pages.length})
          </h2>
          <div className="upload-pages">
            {pages.map((page) => (
              <details key={page.page_number} className="upload-pages__item">
                <summary>
                  Page {page.page_number}
                  <span className="upload-pages__meta">
                    {page.text.trim() ? `${page.text.length.toLocaleString()} characters` : "No text"}
                  </span>
                </summary>
                <p className="upload-pages__text">
                  {page.text.trim() ? page.text : "(no text extracted from this page)"}
                </p>
              </details>
            ))}
          </div>
        </section>
      ) : null}

      {document.extraction.tables.length > 0 ? (
        <details className="upload-details">
          <summary>Tables ({document.extraction.tables.length})</summary>
          <div className="upload-tables">
            {document.extraction.tables.map((table, tableIndex) => (
              <table key={tableIndex} className="upload-table">
                <tbody>
                  {table.rows.map((row, rowIndex) => (
                    <tr key={rowIndex}>
                      {row.map((cell, cellIndex) => (
                        <td key={cellIndex}>{cell}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            ))}
          </div>
        </details>
      ) : null}

      <details className="upload-details">
        <summary>Extracted resume text</summary>
        <div className="upload-text-toolbar">
          <button
            type="button"
            className="upload-button upload-button--small"
            onClick={handleCopyText}
            disabled={!rawText}
          >
            {copyState === "copied" ? (
              <>
                <CheckIcon className="upload-icon upload-icon--sm" />
                <span>Copied</span>
              </>
            ) : (
              <span>{copyState === "failed" ? "Copy failed" : "Copy text"}</span>
            )}
          </button>
        </div>
        {rawText.trim() ? (
          <pre className="upload-raw-text">{rawText}</pre>
        ) : (
          <p className="upload-result__empty">No text could be extracted from this document.</p>
        )}
      </details>
    </div>
  )
}
