import type { SectionEntry } from "@/lib/ingestion/types"

type EntryListProps = {
  entries: SectionEntry[]
}

function formatLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase())
}

function renderValue(key: string, value: unknown) {
  if (key === "raw_text" && typeof value === "string") {
    return <pre className="upload-entry-fields__raw">{value}</pre>
  }
  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <span className="upload-entry-fields__muted">None</span>
    }
    return (
      <ul className="upload-entry-fields__list">
        {value.map((item, index) => (
          <li key={index}>
            {typeof item === "object" && item !== null ? JSON.stringify(item) : String(item)}
          </li>
        ))}
      </ul>
    )
  }
  if (typeof value === "boolean") {
    return value ? "Yes" : "No"
  }
  if (typeof value === "object" && value !== null) {
    return JSON.stringify(value)
  }
  return String(value)
}

export function EntryList({ entries }: EntryListProps) {
  if (entries.length === 0) {
    return null
  }
  return (
    <div className="upload-entries">
      <h3 className="upload-entries__title">
        Structured entries <span className="upload-entries__count">{entries.length}</span>
      </h3>
      <ol className="upload-entries__list">
        {entries.map((entry, index) => {
          const fields = Object.entries(entry).filter(
            ([, value]) =>
              value !== null &&
              value !== "" &&
              !(Array.isArray(value) && value.length === 0),
          )
          return (
            <li key={index} className="upload-entries__item">
              {fields.length > 0 ? (
                <dl className="upload-entry-fields">
                  {fields.map(([key, value]) => (
                    <div
                      key={key}
                      className={
                        Array.isArray(value) || key === "raw_text"
                          ? "upload-entry-fields__wide"
                          : undefined
                      }
                    >
                      <dt>{formatLabel(key)}</dt>
                      <dd>{renderValue(key, value)}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <p className="upload-entry-fields__muted">No structured fields extracted.</p>
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
