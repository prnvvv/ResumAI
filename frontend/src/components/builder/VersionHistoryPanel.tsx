import { useEffect, useRef, useState, type FormEvent } from "react"
import clsx from "clsx"
import {
  BuilderApiError,
  getVersion,
  listVersions,
} from "@/lib/builder/api"
import { formatDateTime } from "@/lib/builder/format"
import {
  resolveSectionHeading,
  visibleLayoutItems,
} from "@/lib/builder/sections"
import type {
  ResumeSnapshot,
  ResumeVersionDetail,
  ResumeVersionItem,
} from "@/lib/builder/types"
import { CloseIcon, HistoryIcon, RestoreIcon, SpinnerIcon, WarningIcon } from "./icons"

type VersionHistoryPanelProps = {
  token: string | null
  resumeId: string
  currentVersionId: string | null
  versionPending: boolean
  disabled?: boolean
  onRequestVersion: (changeSummary?: string) => void
  onRestore: (versionId: string) => Promise<string | null>
}

function statusLabel(status: string): string {
  if (status === "ready_for_generation") return "Ready for generation"
  if (status === "archived") return "Archived"
  return "Draft"
}

function snapshotCounts(snapshot: ResumeSnapshot) {
  const content = snapshot.original_content
  return [
    { label: "Education", value: content.education.length },
    { label: "Experience", value: content.experience.length },
    { label: "Internships", value: content.internships.length },
    { label: "Projects", value: content.projects.length },
    {
      label: "Skills",
      value: content.skills.reduce((total, category) => total + category.skills.length, 0),
    },
    { label: "Custom sections", value: content.custom_sections.length },
  ]
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof BuilderApiError ? error.message : fallback
}

export function VersionHistoryPanel({
  token,
  resumeId,
  currentVersionId,
  versionPending,
  disabled,
  onRequestVersion,
  onRestore,
}: VersionHistoryPanelProps) {
  const [items, setItems] = useState<ResumeVersionItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [summary, setSummary] = useState("")
  const [listNonce, setListNonce] = useState(0)

  const [detail, setDetail] = useState<ResumeVersionDetail | null>(null)
  const [detailLoadingId, setDetailLoadingId] = useState<string | null>(null)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [restoreArmed, setRestoreArmed] = useState(false)
  const [restoring, setRestoring] = useState(false)
  const [restoreError, setRestoreError] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    if (!token) return
    const controller = new AbortController()
    listVersions(token, resumeId, { limit: 50 }, controller.signal)
      .then((response) => {
        if (controller.signal.aborted) return
        setError(null)
        setItems(response.items)
        setTotal(response.total)
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return
        setError(errorMessage(cause, "Couldn't load version history."))
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [token, resumeId, currentVersionId, listNonce])

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (detail && !dialog.open) dialog.showModal()
    if (!detail && dialog.open) dialog.close()
  }, [detail])

  const closeDetail = () => {
    setDetail(null)
    setRestoreArmed(false)
    setRestoreError(null)
  }

  const handleSaveVersion = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (disabled) return
    const trimmed = summary.trim()
    setSummary("")
    onRequestVersion(trimmed || undefined)
  }

  const openDetail = async (versionId: string) => {
    if (!token) return
    setDetailError(null)
    setDetailLoadingId(versionId)
    try {
      const loaded = await getVersion(token, resumeId, versionId)
      setDetail(loaded)
      setRestoreArmed(false)
      setRestoreError(null)
    } catch (cause) {
      setDetailError(errorMessage(cause, "Couldn't load that version snapshot."))
    } finally {
      setDetailLoadingId(null)
    }
  }

  const confirmRestore = async () => {
    if (!detail) return
    setRestoring(true)
    setRestoreError(null)
    try {
      const failure = await onRestore(detail.version_id)
      setListNonce((value) => value + 1)
      if (failure) {
        setRestoreError(failure)
      } else {
        closeDetail()
      }
    } finally {
      setRestoring(false)
    }
  }

  const visibleSnapshotSections = detail
    ? visibleLayoutItems(
        detail.snapshot.original_content,
        detail.snapshot.section_configuration,
      )
    : []

  return (
    <section className="builder-panel" aria-labelledby="versions-heading">
      <header className="builder-panel__header">
        <div className="builder-panel__copy">
          <h3 id="versions-heading" className="builder-panel__title">
            Version history
          </h3>
          <p className="builder-panel__description">
            Snapshots are created when a resume is created, when you save a version, and
            automatically at intervals and every few revisions. Restoring a version creates a
            new revision and snapshot, so earlier history is never overwritten.
          </p>
        </div>
      </header>

      <form className="builder-version-save" onSubmit={handleSaveVersion}>
        <div className="builder-field">
          <label className="builder-field__label" htmlFor="version-summary">
            Save a version snapshot
          </label>
          <div className="builder-version-save__row">
            <input
              id="version-summary"
              className="builder-input"
              type="text"
              value={summary}
              maxLength={255}
              placeholder="What changed? e.g. Rewrote backend bullets"
              disabled={disabled || versionPending}
              onChange={(event) => setSummary(event.target.value)}
            />
            <button
              type="submit"
              className="builder-button builder-button--primary"
              disabled={disabled || versionPending}
            >
              {versionPending ? (
                <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
              ) : (
                <HistoryIcon className="builder-icon builder-icon--sm" />
              )}
              <span>{versionPending ? "Saving version…" : "Save version"}</span>
            </button>
          </div>
          <p className="builder-field__hint">
            The change summary is optional and kept with the snapshot.
          </p>
        </div>
      </form>

      {error || detailError ? (
        <p className="builder-notice builder-notice--error" role="alert">
          <WarningIcon className="builder-icon builder-icon--sm" />
          <span>{detailError ?? error}</span>
        </p>
      ) : null}

      {loading && items.length === 0 ? (
        <p className="builder-loading" role="status">
          <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
          <span>Loading versions…</span>
        </p>
      ) : items.length === 0 ? (
        <p className="builder-empty">
          {loading ? "Loading versions…" : "No saved versions yet."}
        </p>
      ) : (
        <ul className="builder-version-list">
          {items.map((item) => {
            const isCurrent = item.version_id === currentVersionId
            const busy = detailLoadingId === item.version_id
            return (
              <li
                key={item.version_id}
                className={clsx("builder-version", isCurrent && "builder-version--current")}
              >
                <div className="builder-version__main">
                  <span className="builder-version__badge">v{item.version_number}</span>
                  <div className="builder-version__text">
                    <p className="builder-version__summary">
                      {item.change_summary?.trim() || "Snapshot without a summary"}
                      {isCurrent ? <span className="builder-tag builder-tag--current">Current</span> : null}
                    </p>
                    <p className="builder-version__meta">{formatDateTime(item.created_at)}</p>
                  </div>
                </div>
                <button
                  type="button"
                  className="builder-button builder-button--ghost builder-button--small"
                  disabled={busy}
                  onClick={() => void openDetail(item.version_id)}
                >
                  {busy ? (
                    <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                  ) : null}
                  <span>{busy ? "Opening…" : "View"}</span>
                </button>
              </li>
            )
          })}
        </ul>
      )}
      {total > items.length ? (
        <p className="builder-hint">
          Showing the newest {items.length} of {total} versions. Older versions are kept.
        </p>
      ) : null}

      <dialog
        ref={dialogRef}
        className="builder-dialog builder-dialog--version"
        aria-labelledby="version-detail-heading"
        onClose={closeDetail}
        onClick={(event) => {
          if (event.target === dialogRef.current && !restoring) closeDetail()
        }}
      >
        {detail ? (
          <div className="builder-dialog__body">
            <header className="builder-dialog__header builder-dialog__header--row">
              <div>
                <p className="builder-dialog__kicker">Version {detail.version_number}</p>
                <h3 id="version-detail-heading" className="builder-dialog__title">
                  {detail.change_summary?.trim() || "Saved snapshot"}
                </h3>
                <p className="builder-dialog__description">
                  Saved {formatDateTime(detail.created_at)}
                </p>
              </div>
              <button
                type="button"
                className="builder-icon-button"
                aria-label="Close version details"
                disabled={restoring}
                onClick={closeDetail}
              >
                <CloseIcon className="builder-icon" />
              </button>
            </header>

            <dl className="builder-version-detail__grid">
              <div>
                <dt>Resume name</dt>
                <dd>{detail.snapshot.resume_name}</dd>
              </div>
              <div>
                <dt>Status</dt>
                <dd>{statusLabel(detail.snapshot.status)}</dd>
              </div>
              {snapshotCounts(detail.snapshot).map((entry) => (
                <div key={entry.label}>
                  <dt>{entry.label}</dt>
                  <dd>{entry.value}</dd>
                </div>
              ))}
            </dl>

            <div className="builder-version-detail__sections">
              <p className="builder-list-editor__label">Visible sections in this snapshot</p>
              {visibleSnapshotSections.length > 0 ? (
                <ul className="builder-version-detail__chips">
                  {visibleSnapshotSections.map((item) => (
                    <li key={item.id} className="builder-chip">
                      {resolveSectionHeading(
                        detail.snapshot.original_content,
                        detail.snapshot.section_configuration,
                        item.id,
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="builder-empty">All sections were hidden in this snapshot.</p>
              )}
            </div>

            {restoreError ? (
              <p className="builder-notice builder-notice--error" role="alert">
                <WarningIcon className="builder-icon builder-icon--sm" />
                <span>{restoreError}</span>
              </p>
            ) : null}

            {restoreArmed ? (
              <div className="builder-restore-confirm">
                <p>
                  Restore version {detail.version_number}? This creates a new revision and
                  snapshot. Your current work stays in history. An archived snapshot returns as
                  a draft.
                </p>
                <div className="builder-dialog__actions">
                  <button
                    type="button"
                    className="builder-button builder-button--secondary"
                    disabled={restoring}
                    onClick={() => setRestoreArmed(false)}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    className="builder-button builder-button--primary"
                    disabled={restoring}
                    onClick={() => void confirmRestore()}
                  >
                    {restoring ? (
                      <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                    ) : (
                      <RestoreIcon className="builder-icon builder-icon--sm" />
                    )}
                    <span>{restoring ? "Restoring…" : "Confirm restore"}</span>
                  </button>
                </div>
              </div>
            ) : (
              <div className="builder-dialog__actions">
                <button
                  type="button"
                  className="builder-button builder-button--secondary"
                  onClick={closeDetail}
                >
                  Close
                </button>
                <button
                  type="button"
                  className="builder-button builder-button--primary"
                  onClick={() => setRestoreArmed(true)}
                >
                  <RestoreIcon className="builder-icon builder-icon--sm" />
                  <span>Restore this version</span>
                </button>
              </div>
            )}
          </div>
        ) : null}
      </dialog>
    </section>
  )
}
