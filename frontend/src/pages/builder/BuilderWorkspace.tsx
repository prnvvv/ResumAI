import { useCallback, useEffect, useRef, useState } from "react"
import clsx from "clsx"
import { handleRoute } from "@/components/landing/nav"
import {
  BuilderApiError,
  getConflictDetails,
  restoreVersion,
  updateResume,
} from "@/lib/builder/api"
import { useBuilderAutosave, type AutosaveState } from "@/lib/builder/autosave"
import { BUILDER_STEPS, type BuilderStepId } from "@/lib/builder/constants"
import { toDraftState } from "@/lib/builder/draft"
import { formatDateTime } from "@/lib/builder/format"
import type { ResumeDataResponse, ResumeDraftState } from "@/lib/builder/types"
import { errorsForStep } from "@/lib/builder/validation"
import {
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  HistoryIcon,
  SpinnerIcon,
  WarningIcon,
} from "@/components/builder/icons"
import { IconButton } from "@/components/builder/Fields"
import { StepAdditional } from "@/components/builder/StepAdditional"
import { StepExperienceEducation } from "@/components/builder/StepExperienceEducation"
import { StepPersonal } from "@/components/builder/StepPersonal"
import { StepPreferences } from "@/components/builder/StepPreferences"
import { StepProjectsSkills } from "@/components/builder/StepProjectsSkills"
import { StepReview } from "@/components/builder/StepReview"
import type { UpdateDraft } from "@/components/builder/stepTypes"
import { BuilderFooter, BuilderHeader } from "./router"

type BuilderWorkspaceProps = {
  initialResume: ResumeDataResponse
  accessToken: string
  userId: string
  onReloadRequested: () => void
}

type LiveMeta = {
  versionId: string | null
  versionNumber: number | null
}

function statusText(status: AutosaveState["status"]): string {
  switch (status) {
    case "saved":
      return "All changes saved"
    case "dirty":
      return "Unsaved changes"
    case "saving":
      return "Saving…"
    case "invalid":
      return "Not saved — fix errors"
    case "error":
      return "Not saved — save failed"
    case "conflict":
      return "Not saved — revision conflict"
  }
}

function AutosavePill({ state }: { state: AutosaveState }) {
  const status = state.status
  return (
    <span
      className={clsx("builder-status-pill", `builder-status-pill--${status}`)}
      role="status"
      aria-live="polite"
    >
      {status === "saved" ? (
        <CheckIcon className="builder-icon builder-icon--sm" />
      ) : status === "saving" ? (
        <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
      ) : status === "dirty" ? (
        <HistoryIcon className="builder-icon builder-icon--sm" />
      ) : (
        <WarningIcon className="builder-icon builder-icon--sm" />
      )}
      <span>{statusText(status)}</span>
    </span>
  )
}

export function BuilderWorkspace({
  initialResume,
  accessToken,
  userId,
  onReloadRequested,
}: BuilderWorkspaceProps) {
  const [activeStep, setActiveStep] = useState<BuilderStepId>("preferences")
  const [archived, setArchived] = useState(initialResume.status === "archived")
  const [liveMeta, setLiveMeta] = useState<LiveMeta>({
    versionId: initialResume.current_version_id,
    versionNumber: initialResume.current_version_number,
  })
  const [unarchiveBusy, setUnarchiveBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const handleSaved = useCallback((response: ResumeDataResponse) => {
    setLiveMeta({
      versionId: response.current_version_id,
      versionNumber: response.current_version_number,
    })
    if (response.status === "archived") setArchived(true)
  }, [])

  const { manager, state } = useBuilderAutosave({
    initialData: initialResume,
    userId,
    getAccessToken: () => accessToken,
    onSaved: handleSaved,
    onReloadRequested,
  })

  const [draft, setDraft] = useState<ResumeDraftState>(() => manager.getDraft())
  const draftRef = useRef(draft)

  useEffect(() => {
    const name = draft.resume_name.trim()
    document.title = `${name || "Untitled resume"} · ResumAI`
  }, [draft.resume_name])

  const updateDraft = useCallback<UpdateDraft>(
    (updater, options) => {
      const next = updater(draftRef.current)
      if (next === draftRef.current) return
      draftRef.current = next
      setDraft(next)
      manager.change(next, options)
    },
    [manager],
  )

  const resumeId = initialResume.resume_id
  const locked = archived || unarchiveBusy

  const handleUnarchive = async () => {
    if (unarchiveBusy) return
    setUnarchiveBusy(true)
    setActionError(null)
    setNotice(null)
    try {
      const response = await updateResume(accessToken, resumeId, {
        status: "draft",
        expected_revision_number: manager.getRevisionNumber(),
      })
      const next = toDraftState(response)
      draftRef.current = next
      setDraft(next)
      setArchived(response.status === "archived")
      setLiveMeta({
        versionId: response.current_version_id,
        versionNumber: response.current_version_number,
      })
      manager.resetToServer(next, response.revision_number)
      setNotice(`Resume restored to draft at revision ${response.revision_number}. You can edit it again.`)
    } catch (cause) {
      if (cause instanceof BuilderApiError) {
        if (cause.code === "revision_conflict") {
          setActionError(
            "This resume changed elsewhere since you opened it. Reload it from My resumes and try again.",
          )
        } else {
          setActionError(cause.message)
        }
      } else {
        setActionError("Couldn't restore this resume to draft. Check your connection and try again.")
      }
    } finally {
      setUnarchiveBusy(false)
    }
  }

  const handleLoadLatest = () => {
    setActionError(null)
    setNotice(null)
    manager.resolveConflictLoadLatest()
  }

  const handleKeepLocal = () => {
    setActionError(null)
    manager.resolveConflictKeepLocal()
  }

  const handleRequestVersion = (changeSummary?: string) => {
    setNotice(null)
    setActionError(null)
    manager.requestVersion(changeSummary)
  }

  const handleRestoreVersion = async (versionId: string): Promise<string | null> => {
    if (locked) {
      return "Restore this archived resume to draft before restoring a version."
    }
    if (manager.getState().status !== "saved") {
      return "Save or resolve your current changes first, so no unsaved work is overwritten."
    }
    try {
      const response = await restoreVersion(
        accessToken,
        resumeId,
        versionId,
        { expected_revision_number: manager.getRevisionNumber() },
      )
      const next = toDraftState(response)
      draftRef.current = next
      setDraft(next)
      setArchived(response.status === "archived")
      setLiveMeta({
        versionId: response.current_version_id,
        versionNumber: response.current_version_number,
      })
      manager.resetToServer(next, response.revision_number)
      setActionError(null)
      setNotice(
        `Restored the snapshot as revision ${response.revision_number}. Your previous work stays in history.`,
      )
      return null
    } catch (cause) {
      if (cause instanceof BuilderApiError) {
        if (cause.code === "revision_conflict") {
          const details = getConflictDetails(cause)
          return details
            ? `This resume is now at revision ${details.currentRevision}. Reload the latest revision before restoring a snapshot.`
            : "This resume changed elsewhere. Reload it before restoring a snapshot."
        }
        return cause.message
      }
      return "Couldn't restore that version. Check your connection and try again."
    }
  }

  const step = BUILDER_STEPS.find((item) => item.id === activeStep) ?? BUILDER_STEPS[0]
  const stepIndex = BUILDER_STEPS.findIndex((item) => item.id === step.id)
  const stepProps = {
    draft,
    errors: state.errors,
    update: updateDraft,
    token: accessToken,
    disabled: locked,
  }

  let stepContent
  switch (step.id) {
    case "preferences":
      stepContent = <StepPreferences {...stepProps} />
      break
    case "personal":
      stepContent = <StepPersonal {...stepProps} />
      break
    case "experience":
      stepContent = <StepExperienceEducation {...stepProps} />
      break
    case "projects":
      stepContent = <StepProjectsSkills {...stepProps} />
      break
    case "additional":
      stepContent = <StepAdditional {...stepProps} />
      break
    case "review":
      stepContent = (
        <StepReview
          {...stepProps}
          resumeId={resumeId}
          liveVersionId={liveMeta.versionId}
          versionPending={state.pendingVersion}
          onRequestVersion={handleRequestVersion}
          onRestoreVersion={handleRestoreVersion}
          onGoToStep={setActiveStep}
        />
      )
      break
  }

  const prevStep = stepIndex > 0 ? BUILDER_STEPS[stepIndex - 1] : null
  const nextStep = stepIndex < BUILDER_STEPS.length - 1 ? BUILDER_STEPS[stepIndex + 1] : null
  const conflict = state.conflict

  return (
    <div className="builder-page">
      <a className="builder-skip" href="#builder-main">
        Skip to resume editor
      </a>
      <BuilderHeader current="builder" authenticated />

      <main className="builder-main" id="builder-main">
        <div className="builder-container builder-workspace">
          <header className="builder-workhead">
            <div className="builder-workhead__top">
              <a
                className="builder-workhead__back"
                href="/resumes"
                onClick={handleRoute("/resumes")}
              >
                <ChevronLeftIcon className="builder-icon builder-icon--sm" />
                <span>My resumes</span>
              </a>
              <AutosavePill state={state} />
            </div>
            <div className="builder-workhead__name-row">
              <div className="builder-workhead__name-field">
                <label className="builder-workhead__name-label" htmlFor="builder-resume-name">
                  Resume name
                </label>
                <input
                  id="builder-resume-name"
                  className="builder-input builder-workhead__name-input"
                  type="text"
                  value={draft.resume_name}
                  maxLength={200}
                  disabled={locked}
                  aria-invalid={Boolean(state.errors.resume_name) || undefined}
                  aria-describedby={
                    state.errors.resume_name
                      ? "builder-resume-name-error"
                      : "builder-resume-name-hint"
                  }
                  onChange={(event) =>
                    updateDraft((current) => ({ ...current, resume_name: event.target.value }))
                  }
                />
                {state.errors.resume_name ? (
                  <p id="builder-resume-name-error" className="builder-field__error" role="alert">
                    {state.errors.resume_name}
                  </p>
                ) : (
                  <p id="builder-resume-name-hint" className="builder-field__hint">
                    Changes save automatically after a short pause.
                  </p>
                )}
              </div>
              <p className="builder-workhead__meta">
                <span>Revision {state.revisionNumber}</span>
                {liveMeta.versionNumber !== null ? (
                  <span>Snapshot v{liveMeta.versionNumber}</span>
                ) : null}
                <span>
                  {state.lastSavedAt !== null
                    ? `Saved ${formatDateTime(new Date(state.lastSavedAt).toISOString())}`
                    : `Updated ${formatDateTime(initialResume.updated_at)}`}
                </span>
              </p>
            </div>
          </header>

          {archived || conflict || state.status === "error" || state.status === "invalid" || (state.restoredLocalDraft && state.status !== "saved") || actionError || notice ? (
            <div className="builder-banners">
              {archived ? (
                <div className="builder-banner builder-banner--archived">
                  <WarningIcon className="builder-icon builder-banner__icon" />
                  <div className="builder-banner__body">
                    <p className="builder-banner__title">This resume is archived</p>
                    <p className="builder-banner__text">
                      Archived resumes are read-only. Restore it to draft to keep editing. Revisions
                      and saved versions stay available.
                    </p>
                    {actionError ? (
                      <p className="builder-banner__error" role="alert">
                        {actionError}
                      </p>
                    ) : null}
                    <div className="builder-banner__actions">
                      <button
                        type="button"
                        className="builder-button builder-button--primary builder-button--small"
                        disabled={unarchiveBusy}
                        onClick={() => void handleUnarchive()}
                      >
                        {unarchiveBusy ? (
                          <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
                        ) : (
                          <HistoryIcon className="builder-icon builder-icon--sm" />
                        )}
                        <span>{unarchiveBusy ? "Restoring…" : "Restore to draft"}</span>
                      </button>
                    </div>
                  </div>
                </div>
              ) : null}

              {conflict ? (
                <div className="builder-banner builder-banner--conflict" role="alert">
                  <WarningIcon className="builder-icon builder-banner__icon" />
                  <div className="builder-banner__body">
                    <p className="builder-banner__title">This resume changed somewhere else</p>
                    <p className="builder-banner__text">
                      Your copy is based on revision {conflict.expectedRevision}, but the server is
                      at revision {conflict.currentRevision}. Your local edits are kept in this
                      browser until you choose what to do.
                    </p>
                    <div className="builder-banner__actions">
                      <button
                        type="button"
                        className="builder-button builder-button--primary builder-button--small"
                        onClick={handleKeepLocal}
                      >
                        <span>Keep my local changes</span>
                      </button>
                      <button
                        type="button"
                        className="builder-button builder-button--secondary builder-button--small"
                        onClick={handleLoadLatest}
                      >
                        <span>Load latest saved version</span>
                      </button>
                    </div>
                  </div>
                </div>
              ) : null}

              {state.status === "error" ? (
                <div className="builder-banner builder-banner--error" role="alert">
                  <WarningIcon className="builder-icon builder-banner__icon" />
                  <div className="builder-banner__body">
                    <p className="builder-banner__title">Your changes are not saved yet</p>
                    <p className="builder-banner__text">
                      {state.message ??
                        "Could not save your changes. Check your connection and try again."}{" "}
                      Your draft stays in this browser until the save succeeds.
                    </p>
                    <div className="builder-banner__actions">
                      <button
                        type="button"
                        className="builder-button builder-button--primary builder-button--small"
                        onClick={() => manager.retry()}
                      >
                        <HistoryIcon className="builder-icon builder-icon--sm" />
                        <span>Retry save</span>
                      </button>
                    </div>
                  </div>
                </div>
              ) : null}

              {state.status === "invalid" ? (
                <div className="builder-banner builder-banner--invalid" role="alert">
                  <WarningIcon className="builder-icon builder-banner__icon" />
                  <div className="builder-banner__body">
                    <p className="builder-banner__title">
                      Some fields need attention before saving
                    </p>
                    <p className="builder-banner__text">
                      {state.message ?? "Fix the highlighted fields to resume autosave."} Your draft
                      is kept in this browser until it can be saved.
                    </p>
                    <div className="builder-banner__actions">
                      <button
                        type="button"
                        className="builder-button builder-button--primary builder-button--small"
                        onClick={() => setActiveStep("review")}
                      >
                        <span>Review issues</span>
                      </button>
                    </div>
                  </div>
                </div>
              ) : null}

              {state.restoredLocalDraft && state.status !== "saved" && state.status !== "conflict" ? (
                <div className="builder-banner builder-banner--local" role="status">
                  <HistoryIcon className="builder-icon builder-banner__icon" />
                  <div className="builder-banner__body">
                    <p className="builder-banner__title">Local draft restored</p>
                    <p className="builder-banner__text">
                      We recovered unsaved edits from this browser. They are saved back to your
                      resume automatically when validation passes.
                    </p>
                  </div>
                </div>
              ) : null}

              {notice ? (
                <div className="builder-banner builder-banner--notice" role="status">
                  <CheckIcon className="builder-icon builder-banner__icon" />
                  <div className="builder-banner__body">
                    <p className="builder-banner__text">{notice}</p>
                  </div>
                  <IconButton label="Dismiss notice" onClick={() => setNotice(null)}>
                    <CloseIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                </div>
              ) : null}
            </div>
          ) : null}

          <nav className="builder-steps" aria-label="Resume builder steps">
            <ol className="builder-steps__list">
              {BUILDER_STEPS.map((item, index) => {
                const current = item.id === step.id
                const issueCount = errorsForStep(state.errors, item.id).length
                return (
                  <li key={item.id} className="builder-steps__item">
                    <button
                      type="button"
                      className={clsx("builder-steps__button", current && "is-current")}
                      aria-current={current ? "step" : undefined}
                      onClick={() => setActiveStep(item.id)}
                    >
                      <span className="builder-steps__index" aria-hidden="true">
                        {String(index + 1).padStart(2, "0")}
                      </span>
                      <span className="builder-steps__labels">
                        <span className="builder-steps__label">{item.shortLabel}</span>
                        <span className="builder-steps__sub">Step {index + 1}</span>
                      </span>
                      {issueCount > 0 ? (
                        <span
                          className="builder-steps__badge"
                          aria-label={`${issueCount} ${issueCount === 1 ? "issue" : "issues"}`}
                        >
                          {issueCount}
                        </span>
                      ) : null}
                    </button>
                  </li>
                )
              })}
            </ol>
          </nav>

          <section className="builder-stage" aria-labelledby="builder-stage-title">
            <header className="builder-stage__header">
              <p className="builder-stage__kicker">{step.kicker}</p>
              <h1 id="builder-stage-title" className="builder-stage__title">
                {step.title}
              </h1>
              <p className="builder-stage__description">{step.description}</p>
            </header>

            <fieldset className="builder-stage__fieldset" disabled={locked}>
              <legend className="builder-sr-only">{step.label}</legend>
              {stepContent}
            </fieldset>

            <footer className="builder-stage__footer">
              <button
                type="button"
                className="builder-button builder-button--secondary builder-button--small"
                disabled={!prevStep}
                onClick={() => {
                  if (prevStep) setActiveStep(prevStep.id)
                }}
              >
                <ChevronLeftIcon className="builder-icon builder-icon--sm" />
                <span>{prevStep ? prevStep.shortLabel : "Previous"}</span>
              </button>
              <span className="builder-stage__progress">
                Step {stepIndex + 1} of {BUILDER_STEPS.length}
              </span>
              <button
                type="button"
                className="builder-button builder-button--primary builder-button--small"
                disabled={!nextStep}
                onClick={() => {
                  if (nextStep) setActiveStep(nextStep.id)
                }}
              >
                <span>{nextStep ? nextStep.shortLabel : "Last step"}</span>
                <ChevronRightIcon className="builder-icon builder-icon--sm" />
              </button>
            </footer>
          </section>
        </div>
      </main>

      <BuilderFooter />
    </div>
  )
}
