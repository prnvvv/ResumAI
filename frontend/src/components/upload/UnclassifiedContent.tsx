import type { UnclassifiedContent as UnclassifiedItem } from "@/lib/ingestion/types"

type UnclassifiedContentProps = {
  items: UnclassifiedItem[]
}

function formatReason(reason: string): string {
  return reason.replace(/_/g, " ")
}

export function UnclassifiedContent({ items }: UnclassifiedContentProps) {
  if (items.length === 0) {
    return null
  }
  return (
    <details className="upload-details upload-unclassified">
      <summary>Unclassified content ({items.length})</summary>
      <ul className="upload-unclassified__list">
        {items.map((item, index) => (
          <li key={index} className="upload-unclassified__item">
            <div className="upload-unclassified__meta">
              {item.page_number != null ? <span>Page {item.page_number}</span> : null}
              <span>Reason: {formatReason(item.reason)}</span>
            </div>
            <pre className="upload-unclassified__text">{item.raw_text}</pre>
          </li>
        ))}
      </ul>
    </details>
  )
}
