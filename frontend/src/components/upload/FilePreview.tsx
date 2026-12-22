import { FileIcon, SpinnerIcon } from "./icons"

export type PreviewSource =
  | { kind: "pdf"; url: string; filename: string }
  | { kind: "docx"; html: string; filename: string }

type FilePreviewProps = {
  source: PreviewSource | null
  loading: boolean
  error: string | null
  emptyHint: string
  title?: string
  subtitle?: string
}

export function FilePreview({
  source,
  loading,
  error,
  emptyHint,
  title = "File preview",
  subtitle,
}: FilePreviewProps) {
  return (
    <section className="upload-preview" aria-labelledby="upload-preview-title" aria-busy={loading}>
      <header className="upload-preview__header">
        <div>
          <h2 id="upload-preview-title" className="upload-preview__title">
            {title}
          </h2>
          <p className="upload-preview__subtitle">
            {source ? source.filename : (subtitle ?? "See your document before you upload it.")}
          </p>
        </div>
      </header>

      <div className="upload-preview__body">
        {loading ? (
          <div className="upload-preview__state" role="status">
            <SpinnerIcon className="upload-spin" />
            <span>Preparing preview…</span>
          </div>
        ) : error ? (
          <div className="upload-preview__state upload-preview__state--error" role="alert">
            <span>{error}</span>
          </div>
        ) : source?.kind === "pdf" ? (
          <iframe className="upload-preview__frame" src={source.url} title={`Preview of ${source.filename}`} />
        ) : source?.kind === "docx" ? (
          <div
            className="upload-preview__docx"
            // Sanitized by renderDocxPreview with a strict tag allowlist and no attributes.
            dangerouslySetInnerHTML={{ __html: source.html }}
          />
        ) : (
          <div className="upload-preview__state upload-preview__state--empty">
            <FileIcon className="upload-preview__empty-icon" />
            <p>{emptyHint}</p>
          </div>
        )}
      </div>
    </section>
  )
}
