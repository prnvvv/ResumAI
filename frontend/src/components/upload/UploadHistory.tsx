import type { ResumeListItem } from "@/lib/ingestion/types"
import { formatBytes, formatDate } from "@/lib/ingestion/validation"
import { EyeIcon, FileIcon, SpinnerIcon, TrashIcon } from "./icons"

type UploadHistoryProps = {
  items: ResumeListItem[]
  loading: boolean
  error: string | null
  busyId: string | null
  onView: (item: ResumeListItem) => void
  onPreview: (item: ResumeListItem) => void
  onDelete: (item: ResumeListItem) => void
}

export function UploadHistory({
  items,
  loading,
  error,
  busyId,
  onView,
  onPreview,
  onDelete,
}: UploadHistoryProps) {
  return (
    <section className="upload-history" id="history" aria-labelledby="upload-history-title">
      <header className="upload-history__header">
        <div>
          <p className="upload-history__kicker">Your workspace</p>
          <h2 id="upload-history-title" className="upload-history__title">
            Previous uploads
          </h2>
          <p className="upload-history__subtitle">
            Private to your account. Open an extraction, preview the original file, or remove it.
          </p>
        </div>
      </header>

      {error ? (
        <p className="upload-notice upload-notice--error" role="alert">
          {error}
        </p>
      ) : null}

      {loading ? (
        <div className="upload-history__state" role="status">
          <SpinnerIcon className="upload-spin" />
          <span>Loading your uploads…</span>
        </div>
      ) : items.length === 0 ? (
        <div className="upload-history__state upload-history__state--empty">
          <FileIcon className="upload-history__empty-icon" />
          <p>No uploads yet. Your completed resumes will appear here.</p>
        </div>
      ) : (
        <ul className="upload-history__list">
          {items.map((item) => {
            const busy = busyId === item.document_id
            const failed = item.status === "failed"
            return (
              <li key={item.document_id} className="upload-history__item">
                <div className="upload-history__file">
                  <span className="upload-history__badge">{item.format.toUpperCase()}</span>
                  <div className="upload-history__info">
                    <p className="upload-history__name">{item.filename}</p>
                    <p className="upload-history__meta">
                      {formatBytes(item.size_bytes)}
                      {" · "}
                      {formatDate(item.created_at)}
                      {item.target_role ? ` · ${item.target_role}` : ""}
                      {item.company_name ? ` · ${item.company_name}` : ""}
                    </p>
                  </div>
                </div>
                <div className="upload-history__side">
                  <span
                    className={`upload-status upload-status--${failed ? "failed" : item.status === "completed" ? "completed" : "active"}`}
                  >
                    {failed ? "Failed" : item.status === "completed" ? "Ready" : item.status}
                  </span>
                  <div className="upload-history__actions">
                    <button
                      type="button"
                      className="upload-button upload-button--small"
                      onClick={() => onView(item)}
                      disabled={busy}
                    >
                      <span>View</span>
                    </button>
                    <button
                      type="button"
                      className="upload-button upload-button--small"
                      onClick={() => onPreview(item)}
                      disabled={busy}
                      aria-label={`Preview ${item.filename}`}
                    >
                      <EyeIcon className="upload-icon upload-icon--sm" />
                    </button>
                    <button
                      type="button"
                      className="upload-button upload-button--small upload-button--danger"
                      onClick={() => onDelete(item)}
                      disabled={busy}
                      aria-label={`Delete ${item.filename}`}
                    >
                      {busy ? (
                        <SpinnerIcon className="upload-icon upload-icon--sm upload-spin" />
                      ) : (
                        <TrashIcon className="upload-icon upload-icon--sm" />
                      )}
                    </button>
                  </div>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
