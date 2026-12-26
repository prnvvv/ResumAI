import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react"
import clsx from "clsx"
import { handleRoute } from "@/components/landing/nav"
import {
  BuilderApiError,
  archiveResume,
  createResume,
  deleteResume,
  duplicateResume,
  listResumes,
} from "@/lib/builder/api"
import { formatDateTime } from "@/lib/builder/format"
import type { ResumeListItem, ResumeStatus } from "@/lib/builder/types"
import {
  ArchiveIcon,
  CloseIcon,
  CopyIcon,
  FileTextIcon,
  PlusIcon,
  SpinnerIcon,
  TrashIcon,
  WarningIcon,
} from "@/components/builder/icons"
import { BuilderFooter, BuilderHeader } from "./router"
import { builderPath, goToBuilderPath } from "./routes"

const PAGE_SIZE = 20

type ResumeDashboardPageProps = {
  accessToken: string
}

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof BuilderApiError ? error.message : fallback
}

function statusLabel(status: ResumeStatus): string {
  if (status === "ready_for_generation") return "Ready for generation"
  if (status === "archived") return "Archived"
  return "Draft"
}

function statusTone(status: ResumeStatus): string {
  if (status === "ready_for_generation") return "ready"
  if (status === "archived") return "archived"
  return "draft"
}

type BusyKind = "archive" | "delete" | "duplicate"

export function ResumeDashboardPage({ accessToken }: ResumeDashboardPageProps) {
  const [items, setItems] = useState<ResumeListItem[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [includeArchived, setIncludeArchived] = useState(false)
  const [reloadNonce, setReloadNonce] = useState(0)

  const [actionError, setActionError] = useState<string | null>(null)
  const [actionMessage, setActionMessage] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [busyKind, setBusyKind] = useState<BusyKind | null>(null)

  const [createOpen, setCreateOpen] = useState(false)
  const [createName, setCreateName] = useState("")
  const [creating, setCreating] = useState(false)
  const [createError, setCreateError] = useState<string | null>(null)
  const [createFieldError, setCreateFieldError] = useState<string | null>(null)
  const createDialogRef = useRef<HTMLDialogElement>(null)
  const pageSeq = useRef(0)

  useEffect(() => {
    document.title = "My resumes · ResumAI"
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const seq = ++pageSeq.current
    listResumes(
      accessToken,
      { includeArchived, limit: PAGE_SIZE, offset: 0 },
      controller.signal,
    )
      .then((response) => {
        if (controller.signal.aborted || pageSeq.current !== seq) return
        setError(null)
        setItems(response.items)
        setTotal(response.total)
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return
        setError(errorMessage(cause, "Couldn't load your resumes. Try again."))
      })
      .finally(() => {
        if (!controller.signal.aborted && pageSeq.current === seq) setLoading(false)
      })
    return () => controller.abort()
  }, [accessToken, includeArchived, reloadNonce])

  useEffect(() => {
    const dialog = createDialogRef.current
    if (!dialog) return
    if (createOpen && !dialog.open) dialog.showModal()
    if (!createOpen && dialog.open) dialog.close()
  }, [createOpen])

  const openCreateDialog = () => {
    setCreateName("")
    setCreateError(null)
    setCreateFieldError(null)
    setCreateOpen(true)
  }

  const closeCreateDialog = () => {
    if (creating) return
    setCreateOpen(false)
  }

  const handleCreate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const name = createName.trim()
    if (!name) {
      setCreateFieldError("Enter a name for the resume.")
      return
    }
    if (name.length > 200) {
      setCreateFieldError("Resume name must be 200 characters or fewer.")
      return
    }
    setCreating(true)
    setCreateError(null)
    setCreateFieldError(null)
    try {
      const created = await createResume(accessToken, { resume_name: name })
      setCreateOpen(false)
      goToBuilderPath(builderPath(created.resume_id))
    } catch (cause) {
      if (cause instanceof BuilderApiError) {
        setCreateError(cause.message)
        if (cause.fields.resume_name) setCreateFieldError(cause.fields.resume_name)
      } else {
        setCreateError("Couldn't create the resume. Try again.")
      }
    } finally {
      setCreating(false)
    }
  }

  const loadMore = async () => {
    const seq = pageSeq.current
    setLoadingMore(true)
    setActionError(null)
    try {
      const response = await listResumes(accessToken, {
        includeArchived,
        limit: PAGE_SIZE,
        offset: items.length,
      })
      if (pageSeq.current !== seq) return
      setItems((current) => {
        const seen = new Set(current.map((item) => item.resume_id))
        return [...current, ...response.items.filter((item) => !seen.has(item.resume_id))]
      })
      setTotal(response.total)
    } catch (cause) {
      setActionError(errorMessage(cause, "Couldn't load more resumes. Try again."))
    } finally {
      setLoadingMore(false)
    }
  }

  const runItemAction = async (
    item: ResumeListItem,
    kind: BusyKind,
    action: () => Promise<void>,
  ) => {
    setBusyId(item.resume_id)
    setBusyKind(kind)
    setActionError(null)
    setActionMessage(null)
    try {
      await action()
    } catch (cause) {
      setActionError(errorMessage(cause, "That action didn't complete. Try again."))
    } finally {
      setBusyId(null)
      setBusyKind(null)
    }
  }

  const handleDuplicate = (item: ResumeListItem) => {
    void runItemAction(item, "duplicate", async () => {
      const copy = await duplicateResume(accessToken, item.resume_id)
      goToBuilderPath(builderPath(copy.resume_id))
    })
  }

  const handleArchive = (item: ResumeListItem) => {
    void runItemAction(item, "archive", async () => {
      await archiveResume(accessToken, item.resume_id)
      setActionMessage(
        `“${item.resume_name}” archived. Turn on “Show archived” to open it and restore it to draft.`,
      )
      setLoading(true)
      setReloadNonce((value) => value + 1)
    })
  }

  const handleDelete = (item: ResumeListItem) => {
    const confirmed = window.confirm(
      `Permanently delete “${item.resume_name}”? Its content and version history cannot be recovered.`,
    )
    if (!confirmed) return
    void runItemAction(item, "delete", async () => {
      await deleteResume(accessToken, item.resume_id)
      setActionMessage(`“${item.resume_name}” deleted.`)
      setLoading(true)
      setReloadNonce((value) => value + 1)
    })
  }

  const hasMore = items.length < total

  return (
    <div className="builder-page">
      <a className="builder-skip" href="#builder-main">
        Skip to resumes
      </a>
      <BuilderHeader current="dashboard" authenticated />

      <main className="builder-main" id="builder-main">
        <div className="builder-container">
          <section className="builder-hero" aria-labelledby="dashboard-title">
            <div className="builder-hero__copy">
              <p className="builder-hero__kicker">Resume Builder · Step 1 of the platform</p>
              <h1 id="dashboard-title" className="builder-hero__title">
                Collect the raw material.
                <br />
                Shape it when you’re ready.
              </h1>
              <p className="builder-hero__text">
                Capture your details, preferences and instructions in structured form. Autosave
                and version history keep every edit safe. AI rewriting and PDF export are not
                part of this phase — nothing here is generated or sent anywhere.
              </p>
            </div>
            <div className="builder-hero__actions">
              <button
                type="button"
                className="builder-button builder-button--primary builder-button--large"
                onClick={openCreateDialog}
              >
                <PlusIcon className="builder-icon" />
                <span>New resume</span>
              </button>
              <p className="builder-hero__note">
                One resume per target role, company or purpose. Master versions can be
                duplicated any time.
              </p>
            </div>
          </section>

          <section className="builder-dashboard" aria-labelledby="resume-list-heading">
            <header className="builder-dashboard__bar">
              <div>
                <h2 id="resume-list-heading" className="builder-dashboard__title">
                  Your resumes
                </h2>
                <p className="builder-dashboard__count" aria-live="polite">
                  {loading ? "Loading…" : `${total} ${total === 1 ? "resume" : "resumes"}`}
                  {includeArchived ? " including archived" : ""}
                </p>
              </div>
              <label className="builder-check builder-dashboard__filter" htmlFor="show-archived">
                <input
                  id="show-archived"
                  type="checkbox"
                  className="builder-check__input"
                  checked={includeArchived}
                  onChange={(event) => {
                    setLoading(true)
                    setError(null)
                    setIncludeArchived(event.target.checked)
                  }}
                />
                <span className="builder-check__label">Show archived</span>
              </label>
            </header>

            {actionMessage ? (
              <p className="builder-notice builder-notice--success" role="status">
                <span>{actionMessage}</span>
              </p>
            ) : null}
            {actionError ? (
              <p className="builder-notice builder-notice--error" role="alert">
                <WarningIcon className="builder-icon builder-icon--sm" />
                <span>{actionError}</span>
              </p>
            ) : null}

            {loading ? (
              <div className="builder-dashboard__state" role="status">
                <SpinnerIcon className="builder-icon builder-spin" />
                <span>Loading your resumes…</span>
              </div>
            ) : error ? (
              <div className="builder-dashboard__state builder-dashboard__state--error" role="alert">
                <WarningIcon className="builder-icon" />
                <p>{error}</p>
                <button
                  type="button"
                  className="builder-button builder-button--secondary builder-button--small"
                  onClick={() => {
                    setLoading(true)
                    setError(null)
                    setReloadNonce((value) => value + 1)
                  }}
                >
                  Retry
                </button>
              </div>
            ) : items.length === 0 ? (
              <div className="builder-dashboard__state builder-dashboard__state--empty">
                <FileTextIcon className="builder-dashboard__empty-icon" />
                <h3 className="builder-dashboard__empty-title">No resumes yet</h3>
                <p>
                  Start with your master resume: contact details, education, experience, projects
                  and skills. You can keep drafts partial and fill in the rest later.
                </p>
                <button
                  type="button"
                  className="builder-button builder-button--primary"
                  onClick={openCreateDialog}
                >
                  <PlusIcon className="builder-icon builder-icon--sm" />
                  <span>Create your first resume</span>
                </button>
              </div>
            ) : (
              <ul className="builder-resume-grid" aria-busy={loading}>
                {items.map((item) => {
                  const busy = busyId === item.resume_id
                  const openHref = builderPath(item.resume_id)
                  return (
                    <li
                      key={item.resume_id}
                      className={clsx(
                        "builder-resume-card",
                        item.status === "archived" && "builder-resume-card--archived",
                      )}
                    >
                      <div className="builder-resume-card__top">
                        <span
                          className={clsx(
                            "builder-status-tag",
                            `builder-status-tag--${statusTone(item.status)}`,
                          )}
                        >
                          {statusLabel(item.status)}
                        </span>
                        <span className="builder-resume-card__rev">
                          Revision {item.revision_number}
                          {item.current_version_number
                            ? ` · v${item.current_version_number}`
                            : ""}
                        </span>
                      </div>
                      <h3 className="builder-resume-card__title">
                        <a href={openHref} onClick={handleRoute(openHref)}>
                          {item.resume_name}
                        </a>
                      </h3>
                      <p className="builder-resume-card__meta">
                        Updated {formatDateTime(item.updated_at)}
                      </p>
                      <div className="builder-resume-card__actions">
                        <a
                          className="builder-button builder-button--primary builder-button--small"
                          href={openHref}
                          onClick={handleRoute(openHref)}
                        >
                          Open
                        </a>
                        <button
                          type="button"
                          className="builder-button builder-button--secondary builder-button--small"
                          disabled={busy}
                          onClick={() => handleDuplicate(item)}
                        >
                          {busy && busyKind === "duplicate" ? (
                            <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                          ) : (
                            <CopyIcon className="builder-icon builder-icon--sm" />
                          )}
                          <span>Duplicate</span>
                        </button>
                        {item.status !== "archived" ? (
                          <button
                            type="button"
                            className="builder-button builder-button--secondary builder-button--small"
                            disabled={busy}
                            onClick={() => handleArchive(item)}
                          >
                            {busy && busyKind === "archive" ? (
                              <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                            ) : (
                              <ArchiveIcon className="builder-icon builder-icon--sm" />
                            )}
                            <span>Archive</span>
                          </button>
                        ) : null}
                        <button
                          type="button"
                          className="builder-button builder-button--danger-ghost builder-button--small"
                          disabled={busy}
                          onClick={() => handleDelete(item)}
                        >
                          {busy && busyKind === "delete" ? (
                            <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                          ) : (
                            <TrashIcon className="builder-icon builder-icon--sm" />
                          )}
                          <span>Delete</span>
                        </button>
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}

            {!loading && !error && hasMore ? (
              <div className="builder-dashboard__more">
                <button
                  type="button"
                  className="builder-button builder-button--secondary"
                  disabled={loadingMore}
                  onClick={() => void loadMore()}
                >
                  {loadingMore ? (
                    <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                  ) : null}
                  <span>{loadingMore ? "Loading…" : "Load more resumes"}</span>
                </button>
              </div>
            ) : null}
          </section>
        </div>
      </main>

      <BuilderFooter />

      <dialog
        ref={createDialogRef}
        className="builder-dialog builder-dialog--create"
        aria-labelledby="create-resume-heading"
        onClose={closeCreateDialog}
        onClick={(event) => {
          if (event.target === createDialogRef.current) closeCreateDialog()
        }}
      >
        <form className="builder-dialog__body" onSubmit={handleCreate}>
          <header className="builder-dialog__header builder-dialog__header--row">
            <div>
              <p className="builder-dialog__kicker">New resume</p>
              <h2 id="create-resume-heading" className="builder-dialog__title">
                Name this resume
              </h2>
              <p className="builder-dialog__description">
                Use a name that tells you the purpose later, such as the role or company. You can
                rename it any time.
              </p>
            </div>
            <button
              type="button"
              className="builder-icon-button"
              aria-label="Close new resume dialog"
              disabled={creating}
              onClick={closeCreateDialog}
            >
              <CloseIcon className="builder-icon" />
            </button>
          </header>

          <div className="builder-field">
            <label className="builder-field__label" htmlFor="new-resume-name">
              Resume name
              <span className="builder-field__required" aria-hidden="true">
                {" "}
                *
              </span>
            </label>
            <input
              id="new-resume-name"
              className="builder-input"
              type="text"
              value={createName}
              maxLength={200}
              autoFocus
              disabled={creating}
              placeholder="e.g. Backend Engineer — Acme Corp"
              aria-invalid={Boolean(createFieldError) || undefined}
              aria-describedby={
                createFieldError ? "new-resume-name-error" : "new-resume-name-hint"
              }
              onChange={(event) => {
                setCreateName(event.target.value)
                setCreateFieldError(null)
                setCreateError(null)
              }}
            />
            {createFieldError ? (
              <p id="new-resume-name-error" className="builder-field__error" role="alert">
                {createFieldError}
              </p>
            ) : (
              <p id="new-resume-name-hint" className="builder-field__hint">
                Up to 200 characters. A first draft snapshot is saved as soon as it is created.
              </p>
            )}
          </div>

          {createError ? (
            <p className="builder-notice builder-notice--error" role="alert">
              <WarningIcon className="builder-icon builder-icon--sm" />
              <span>{createError}</span>
            </p>
          ) : null}

          <div className="builder-dialog__actions">
            <button
              type="button"
              className="builder-button builder-button--secondary"
              disabled={creating}
              onClick={closeCreateDialog}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="builder-button builder-button--primary"
              disabled={creating || createName.trim() === ""}
            >
              {creating ? (
                <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
              ) : (
                <PlusIcon className="builder-icon builder-icon--sm" />
              )}
              <span>{creating ? "Creating…" : "Create and open builder"}</span>
            </button>
          </div>
        </form>
      </dialog>
    </div>
  )
}
