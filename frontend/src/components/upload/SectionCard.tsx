import { useState } from "react"
import type { ExtractedSection } from "@/lib/ingestion/types"
import { EntryList } from "./EntryList"

type SectionCardProps = {
  section: ExtractedSection
  index: number
}

function pageLabel(section: ExtractedSection): string {
  const start = section.page_start ?? section.page_number
  const end = section.page_end ?? start
  if (start == null) {
    return "Document"
  }
  if (end != null && end !== start) {
    return `Pages ${start}-${end}`
  }
  return `Page ${start}`
}

function formatMethod(method: string | undefined): string {
  if (!method) {
    return "Not reported"
  }
  return method.replace(/_/g, " ")
}

export function SectionCard({ section, index }: SectionCardProps) {
  const [isOpen, setIsOpen] = useState(false)
  const contentId = `section-content-${index}`
  const canonical = section.canonical_name ?? "unclassified"
  const entries = section.entries ?? []
  const subsections = section.subsections ?? []
  const rawText = section.raw_text ?? section.content
  const confidence =
    section.confidence != null ? `${Math.round(section.confidence * 100)}%` : "Not reported"

  return (
    <li className="upload-sections__item">
      <button
        type="button"
        className="upload-sections__toggle"
        aria-expanded={isOpen}
        aria-controls={contentId}
        onClick={() => setIsOpen((open) => !open)}
      >
        <span className="upload-sections__heading">{section.heading}</span>
        <span className="upload-sections__meta">
          <span className="upload-badge">{canonical}</span>
          {entries.length > 0 ? (
            <span>
              {entries.length} {entries.length === 1 ? "entry" : "entries"}
            </span>
          ) : null}
          <span>{pageLabel(section)}</span>
          <span aria-hidden="true">{isOpen ? "−" : "+"}</span>
        </span>
      </button>
      {isOpen ? (
        <div className="upload-sections__body" id={contentId}>
          <dl className="upload-sections__facts">
            <div>
              <dt>Canonical section</dt>
              <dd>{canonical}</dd>
            </div>
            <div>
              <dt>Detection method</dt>
              <dd>{formatMethod(section.detection_method)}</dd>
            </div>
            <div>
              <dt>Confidence</dt>
              <dd>{confidence}</dd>
            </div>
            <div>
              <dt>Page reference</dt>
              <dd>{pageLabel(section)}</dd>
            </div>
          </dl>
          {subsections.length > 0 ? (
            <div className="upload-subsections">
              <h3 className="upload-entries__title">Subsections</h3>
              <ul className="upload-subsections__list">
                {subsections.map((subsection, subsectionIndex) => (
                  <li key={`${subsection.title}-${subsectionIndex}`} className="upload-subsections__item">
                    <h4 className="upload-subsections__title">{subsection.title}</h4>
                    {subsection.items.length > 0 ? (
                      <ul className="upload-subsections__items">
                        {subsection.items.map((item, itemIndex) => (
                          <li key={`${item}-${itemIndex}`}>{item}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="upload-entry-fields__muted">No items extracted.</p>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          <EntryList entries={entries} />
          <div className="upload-sections__raw-block">
            <h3 className="upload-entries__title">Raw text</h3>
            {rawText.trim() ? (
              <pre className="upload-sections__raw">{rawText}</pre>
            ) : (
              <p className="upload-result__empty">No content under this heading.</p>
            )}
          </div>
        </div>
      ) : null}
    </li>
  )
}
