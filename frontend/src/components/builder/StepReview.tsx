import { useId, useState } from "react"
import { BUILDER_STEPS, createInstructionItem } from "@/lib/builder/constants"
import type { BuilderStepId } from "@/lib/builder/constants"
import { moveInList } from "@/lib/builder/draft"
import type { InstructionItem, ResumeDraftState } from "@/lib/builder/types"
import {
  humanizeErrorKey,
  stepForErrorKey,
} from "@/lib/builder/validation"
import { IconButton, TextAreaField, TrashButton } from "./Fields"
import {
  ArrowDownIcon,
  ArrowUpIcon,
  CheckIcon,
  PlusIcon,
  WarningIcon,
} from "./icons"
import { SectionLayoutManager } from "./SectionLayoutManager"
import { VersionHistoryPanel } from "./VersionHistoryPanel"
import type { StepProps } from "./stepTypes"

export type StepReviewProps = StepProps & {
  resumeId: string
  liveVersionId: string | null
  versionPending: boolean
  onRequestVersion: (changeSummary?: string) => void
  onRestoreVersion: (versionId: string) => Promise<string | null>
  onGoToStep: (stepId: BuilderStepId) => void
}

type ChecklistItem = { id: string; label: string; met: boolean }

function buildChecklist(draft: ResumeDraftState): ChecklistItem[] {
  const content = draft.original_content
  const personal = content.personal_info
  return [
    {
      id: "name",
      label: "Full name added",
      met: personal.full_name.trim().length > 0,
    },
    {
      id: "contact",
      label: "At least one contact method (email or phone)",
      met: personal.email.trim().length > 0 || personal.phone.trim().length > 0,
    },
    {
      id: "summary",
      label: "Professional summary started",
      met: content.summary.summary.trim().length > 0,
    },
    {
      id: "background",
      label: "At least one education, experience, internship or project entry",
      met:
        content.education.length +
          content.experience.length +
          content.internships.length +
          content.projects.length >
        0,
    },
    {
      id: "skills",
      label: "At least one skill listed",
      met: content.skills.some((category) => category.skills.some((skill) => skill.name.trim())),
    },
  ]
}

function stepShortLabel(stepId: BuilderStepId): string {
  return BUILDER_STEPS.find((step) => step.id === stepId)?.shortLabel ?? "step"
}

export function StepReview({
  draft,
  errors,
  update,
  token,
  disabled,
  resumeId,
  liveVersionId,
  versionPending,
  onRequestVersion,
  onRestoreVersion,
  onGoToStep,
}: StepReviewProps) {
  const checklist = buildChecklist(draft)
  const errorEntries = Object.entries(errors)
  const visibleErrors = errorEntries.slice(0, 12)
  const hiddenErrorCount = errorEntries.length - visibleErrors.length

  const instructions = draft.instructions
  const [pendingInstruction, setPendingInstruction] = useState("")
  const pendingId = useId()
  const [instructionError, setInstructionError] = useState<string | null>(null)

  const setInstructions = (
    items: InstructionItem[],
    options?: { immediate?: boolean },
  ) => {
    update((current) => ({ ...current, instructions: items }), options)
  }

  const addInstruction = () => {
    const text = pendingInstruction.trim()
    if (!text) {
      setInstructionError("Enter the instruction before adding it.")
      return
    }
    if (text.length > 1000) {
      setInstructionError("Instructions must be 1000 characters or fewer.")
      return
    }
    if (instructions.length >= 100) {
      setInstructionError("You can add up to 100 instructions.")
      return
    }
    setInstructionError(null)
    setPendingInstruction("")
    update(
      (current) => ({
        ...current,
        instructions: [...current.instructions, createInstructionItem(text)],
      }),
      { immediate: true },
    )
  }

  const isReady = draft.status === "ready_for_generation"

  return (
    <div className="builder-step">
      <section className="builder-panel" aria-labelledby="readiness-heading">
        <header className="builder-panel__header">
          <div className="builder-panel__copy">
            <h3 id="readiness-heading" className="builder-panel__title">
              Readiness and status
            </h3>
            <p className="builder-panel__description">
              “Ready for generation” only marks that the basics are in place for a later phase.
              Nothing is generated, sent or compiled here.
            </p>
          </div>
        </header>

        <div className="builder-status-switch" role="group" aria-label="Resume status">
          <button
            type="button"
            className="builder-status-option"
            aria-pressed={!isReady}
            disabled={disabled}
            onClick={() =>
              update((current) => ({ ...current, status: "draft" }), { immediate: true })
            }
          >
            <span className="builder-status-option__title">Draft</span>
            <span className="builder-status-option__desc">
              Work in progress. Partial data is fine.
            </span>
          </button>
          <button
            type="button"
            className="builder-status-option"
            aria-pressed={isReady}
            disabled={disabled}
            onClick={() =>
              update(
                (current) => ({ ...current, status: "ready_for_generation" }),
                { immediate: true },
              )
            }
          >
            <span className="builder-status-option__title">Ready for generation</span>
            <span className="builder-status-option__desc">
              Requires a full name and an email or phone.
            </span>
          </button>
        </div>

        {isReady && errorEntries.length === 0 ? (
          <p className="builder-notice builder-notice--success" role="status">
            <CheckIcon className="builder-icon builder-icon--sm" />
            <span>
              This resume is marked ready for generation. Content generation will arrive in a
              later phase.
            </span>
          </p>
        ) : null}

        <div className="builder-checklist-wrap">
          <p className="builder-list-editor__label">Completeness checklist</p>
          <ul className="builder-checklist">
            {checklist.map((item) => (
              <li
                key={item.id}
                className={item.met ? "builder-checklist__item is-met" : "builder-checklist__item"}
              >
                <span className="builder-checklist__mark" aria-hidden="true">
                  {item.met ? <CheckIcon className="builder-icon builder-icon--sm" /> : null}
                </span>
                <span>{item.label}</span>
                <span className="builder-sr-only">{item.met ? " — complete" : " — not added"}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {errorEntries.length > 0 ? (
        <section className="builder-panel builder-panel--issues" aria-labelledby="issues-heading">
          <header className="builder-panel__header">
            <div className="builder-panel__copy">
              <h3 id="issues-heading" className="builder-panel__title">
                <WarningIcon className="builder-icon builder-icon--sm" />
                <span>Resolve before changes can save</span>
              </h3>
              <p className="builder-panel__description">
                Autosave is paused while a field has an error. Your draft is kept in this browser
                until it can be saved.
              </p>
            </div>
          </header>
          <ul className="builder-issue-list">
            {visibleErrors.map(([key, message]) => {
              const stepId = stepForErrorKey(key)
              return (
                <li key={key} className="builder-issue">
                  <div className="builder-issue__text">
                    <p className="builder-issue__where">{humanizeErrorKey(key)}</p>
                    <p className="builder-issue__message">{message}</p>
                  </div>
                  <button
                    type="button"
                    className="builder-button builder-button--ghost builder-button--small"
                    onClick={() => onGoToStep(stepId)}
                  >
                    Go to {stepShortLabel(stepId)}
                  </button>
                </li>
              )
            })}
          </ul>
          {hiddenErrorCount > 0 ? (
            <p className="builder-hint">
              …and {hiddenErrorCount} more {hiddenErrorCount === 1 ? "issue" : "issues"}. Fix
              these first, then review the rest.
            </p>
          ) : null}
        </section>
      ) : null}

      <section className="builder-panel" aria-labelledby="instructions-heading">
        <header className="builder-panel__header">
          <div className="builder-panel__copy">
            <h3 id="instructions-heading" className="builder-panel__title">
              Instructions for future edits
            </h3>
            <p className="builder-panel__description">
              Optional standing notes for later AI-assisted editing, such as tone, emphasis or
              length. They are stored as structured data and nothing is executed in this phase.
            </p>
          </div>
        </header>

        {instructions.length > 0 ? (
          <ul className="builder-instruction-list">
            {instructions.map((instruction, index) => (
              <li key={instruction.id} className="builder-instruction">
                <TextAreaField
                  id={`instruction-${index}-text`}
                  label={`Instruction ${index + 1}`}
                  value={instruction.text}
                  onChange={(value) => {
                    setInstructions(
                      instructions.map((item) =>
                        item.id === instruction.id ? { ...item, text: value } : item,
                      ),
                    )
                  }}
                  maxLength={1000}
                  rows={2}
                  disabled={disabled}
                  error={errors[`instructions.${index}.text`]}
                  className="builder-instruction__field"
                />
                <div className="builder-instruction__actions">
                  <IconButton
                    label={`Move instruction ${index + 1} up`}
                    disabled={disabled || index === 0}
                    onClick={() =>
                      setInstructions(moveInList(instructions, index, -1), { immediate: true })
                    }
                  >
                    <ArrowUpIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <IconButton
                    label={`Move instruction ${index + 1} down`}
                    disabled={disabled || index === instructions.length - 1}
                    onClick={() =>
                      setInstructions(moveInList(instructions, index, 1), { immediate: true })
                    }
                  >
                    <ArrowDownIcon className="builder-icon builder-icon--sm" />
                  </IconButton>
                  <TrashButton
                    label={`Remove instruction ${index + 1}`}
                    tone="danger"
                    disabled={disabled}
                    onClick={() =>
                      setInstructions(
                        instructions.filter((item) => item.id !== instruction.id),
                        { immediate: true },
                      )
                    }
                  />
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="builder-empty">
            No instructions yet. Add one only if you have a standing preference for later
            editing.
          </p>
        )}

        <div className="builder-list-editor__add">
          <label className="builder-sr-only" htmlFor={pendingId}>
            New instruction
          </label>
          <input
            id={pendingId}
            className="builder-input"
            type="text"
            value={pendingInstruction}
            placeholder="e.g. Emphasise backend and distributed systems work"
            maxLength={1000}
            disabled={disabled || instructions.length >= 100}
            aria-invalid={Boolean(instructionError) || undefined}
            aria-describedby={instructionError ? `${pendingId}-error` : undefined}
            onChange={(event) => {
              setPendingInstruction(event.target.value)
              setInstructionError(null)
            }}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault()
                addInstruction()
              }
            }}
          />
          <button
            type="button"
            className="builder-button builder-button--secondary builder-button--small"
            disabled={disabled || pendingInstruction.trim() === "" || instructions.length >= 100}
            onClick={addInstruction}
          >
            <PlusIcon className="builder-icon builder-icon--sm" />
            <span>Add instruction</span>
          </button>
        </div>
        {instructionError ? (
          <p id={`${pendingId}-error`} className="builder-field__error" role="alert">
            {instructionError}
          </p>
        ) : null}
      </section>

      <SectionLayoutManager draft={draft} update={update} disabled={disabled} />

      <VersionHistoryPanel
        token={token}
        resumeId={resumeId}
        currentVersionId={liveVersionId}
        versionPending={versionPending}
        disabled={disabled}
        onRequestVersion={onRequestVersion}
        onRestore={onRestoreVersion}
      />
    </div>
  )
}
