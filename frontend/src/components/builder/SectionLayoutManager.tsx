import { useEffect, useRef, useState } from "react"
import clsx from "clsx"
import {
  combineSections,
  combinableCandidates,
  entryDisplayLabel,
  layoutItems,
  moveCombinedEntry,
  moveLayoutSection,
  renameSection,
  resolveSectionHeading,
  splitCombinedSection,
  suggestedCombinedHeading,
  toggleSectionHidden,
  type LayoutItem,
} from "@/lib/builder/sections"
import type { ResumeDraftState, SectionConfiguration } from "@/lib/builder/types"
import { IconButton } from "./Fields"
import { ArrowDownIcon, ArrowUpIcon, CombineIcon, WarningIcon } from "./icons"
import type { UpdateDraft } from "./stepTypes"

type SectionLayoutManagerProps = {
  draft: ResumeDraftState
  update: UpdateDraft
  disabled?: boolean
}

export function SectionLayoutManager({ draft, update, disabled }: SectionLayoutManagerProps) {
  const content = draft.original_content
  const config = draft.section_configuration
  const items = layoutItems(content, config)
  const candidates = combinableCandidates(content, config)

  const [layoutError, setLayoutError] = useState<string | null>(null)
  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [renameValue, setRenameValue] = useState("")
  const [renameError, setRenameError] = useState<string | null>(null)
  const [combineOpen, setCombineOpen] = useState(false)
  const [selected, setSelected] = useState<string[]>([])
  const [combineHeading, setCombineHeading] = useState("")
  const [headingTouched, setHeadingTouched] = useState(false)
  const [combineError, setCombineError] = useState<string | null>(null)
  const combineDialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = combineDialogRef.current
    if (!dialog) return
    if (combineOpen && !dialog.open) dialog.showModal()
    if (!combineOpen && dialog.open) dialog.close()
  }, [combineOpen])

  const applyConfiguration = (nextConfig: SectionConfiguration) => {
    setLayoutError(null)
    update(
      (current) => ({ ...current, section_configuration: nextConfig }),
      { immediate: true },
    )
  }

  const applyRename = (next: {
    content: ResumeDraftState["original_content"]
    configuration: SectionConfiguration
  }) => {
    update(
      (current) => ({
        ...current,
        original_content: next.content,
        section_configuration: next.configuration,
      }),
      { immediate: true },
    )
  }

  const startRename = (item: LayoutItem) => {
    setRenamingId(item.id)
    setRenameValue(item.heading)
    setRenameError(null)
  }

  const cancelRename = () => {
    setRenamingId(null)
    setRenameError(null)
  }

  const commitRename = (item: LayoutItem) => {
    const value = renameValue.trim()
    if (!value) {
      setRenameError("Enter a heading.")
      return
    }
    if (value.length > 100) {
      setRenameError("Headings must be 100 characters or fewer.")
      return
    }
    const next = renameSection(content, config, item.id, value)
    applyRename(next)
    setRenamingId(null)
    setRenameError(null)
  }

  const resetRename = (item: LayoutItem) => {
    if (item.kind !== "section" || item.isCustom) return
    const next = renameSection(content, config, item.id, "")
    applyRename(next)
    setRenamingId(null)
    setRenameError(null)
  }

  const openCombine = () => {
    setSelected([])
    setCombineHeading("")
    setHeadingTouched(false)
    setCombineError(null)
    setCombineOpen(true)
  }

  const toggleCandidate = (candidateId: string) => {
    const nextSet = new Set(selected)
    if (nextSet.has(candidateId)) {
      nextSet.delete(candidateId)
    } else {
      nextSet.add(candidateId)
    }
    const nextSelected = candidates
      .filter((candidate) => nextSet.has(candidate.id))
      .map((candidate) => candidate.id)
    setSelected(nextSelected)
    setCombineError(null)
    if (!headingTouched) {
      setCombineHeading(
        suggestedCombinedHeading(
          candidates
            .filter((candidate) => nextSet.has(candidate.id))
            .map((candidate) => candidate.heading),
        ),
      )
    }
  }

  const submitCombine = () => {
    const result = combineSections(content, config, selected, combineHeading)
    if (!result.ok) {
      setCombineError(result.error)
      return
    }
    update(
      (current) => ({ ...current, section_configuration: result.configuration }),
      { immediate: true },
    )
    setLayoutError(null)
    setCombineOpen(false)
  }

  return (
    <section className="builder-panel" aria-labelledby="layout-heading">
      <header className="builder-panel__header">
        <div className="builder-panel__copy">
          <h3 id="layout-heading" className="builder-panel__title">
            Section layout
          </h3>
          <p className="builder-panel__description">
            Reorder, rename, hide or combine sections. Hiding never deletes content. Combining
            groups sections under one heading without moving entries out of their original
            sections, and splitting restores the originals.
          </p>
        </div>
        <button
          type="button"
          className="builder-button builder-button--secondary builder-button--small"
          disabled={disabled || candidates.length < 2}
          onClick={openCombine}
        >
          <CombineIcon className="builder-icon builder-icon--sm" />
          <span>Combine sections</span>
        </button>
      </header>

      {candidates.length < 2 ? (
        <p className="builder-hint">
          Combining is available when at least two entry-based sections are not already combined.
          Personal info, summary and skills stay on their own.
        </p>
      ) : null}

      {layoutError ? (
        <p className="builder-notice builder-notice--error" role="alert">
          <WarningIcon className="builder-icon builder-icon--sm" />
          <span>{layoutError}</span>
        </p>
      ) : null}

      <ul className="builder-layout">
        {items.map((item, index) => {
          const isRenaming = renamingId === item.id
          const renameId = `rename-${item.id}`
          const renameErrorId = `${renameId}-error`
          const canResetHeading =
            item.kind === "section" && !item.isCustom && Boolean(config.custom_headings[item.id])
          return (
            <li
              key={item.id}
              className={clsx("builder-layout__row", item.hidden && "builder-layout__row--hidden")}
            >
              <div className="builder-layout__main">
                <div className="builder-layout__info">
                  <span className="builder-layout__index" aria-hidden="true">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <div className="builder-layout__text">
                    {isRenaming ? (
                      <form
                        className="builder-layout__rename"
                        onSubmit={(event) => {
                          event.preventDefault()
                          commitRename(item)
                        }}
                      >
                        <label className="builder-sr-only" htmlFor={renameId}>
                          Heading for {item.heading}
                        </label>
                        <div className="builder-layout__rename-row">
                          <input
                            id={renameId}
                            className="builder-input"
                            type="text"
                            value={renameValue}
                            maxLength={120}
                            autoFocus
                            disabled={disabled}
                            aria-invalid={Boolean(renameError) || undefined}
                            aria-describedby={renameError ? renameErrorId : undefined}
                            onChange={(event) => {
                              setRenameValue(event.target.value)
                              setRenameError(null)
                            }}
                          />
                          <div className="builder-layout__rename-actions">
                            <button
                              type="submit"
                              className="builder-button builder-button--primary builder-button--small"
                              disabled={disabled}
                            >
                              Save heading
                            </button>
                            {canResetHeading ? (
                              <button
                                type="button"
                                className="builder-button builder-button--ghost builder-button--small"
                                disabled={disabled}
                                onClick={() => resetRename(item)}
                              >
                                Use default
                              </button>
                            ) : null}
                            <button
                              type="button"
                              className="builder-button builder-button--ghost builder-button--small"
                              onClick={cancelRename}
                            >
                              Cancel
                            </button>
                          </div>
                        </div>
                        {renameError ? (
                          <p id={renameErrorId} className="builder-field__error" role="alert">
                            {renameError}
                          </p>
                        ) : null}
                      </form>
                    ) : (
                      <div className="builder-layout__heading-line">
                        <h4 className="builder-layout__heading">{item.heading}</h4>
                        {item.kind === "combined" ? (
                          <span className="builder-tag builder-tag--combined">
                            Combined · {item.combo.section_ids.length} sections
                          </span>
                        ) : null}
                        {item.kind === "section" && item.isCustom ? (
                          <span className="builder-tag">Custom</span>
                        ) : null}
                        {item.hidden ? (
                          <span className="builder-tag builder-tag--muted">Hidden</span>
                        ) : null}
                        {item.kind === "section" && item.combinable ? (
                          <span className="builder-layout__meta">
                            {item.entryCount} {item.entryCount === 1 ? "entry" : "entries"}
                          </span>
                        ) : null}
                      </div>
                    )}
                    {item.kind === "combined" ? (
                      <p className="builder-layout__sub">
                        {item.combo.section_ids
                          .map((sectionId) => resolveSectionHeading(content, config, sectionId))
                          .join(" + ")}
                      </p>
                    ) : null}
                  </div>
                </div>
                {!isRenaming ? (
                  <div className="builder-layout__actions">
                    <IconButton
                      label={`Move ${item.heading} up`}
                      disabled={disabled || item.hidden || index === 0}
                      onClick={() =>
                        applyConfiguration(moveLayoutSection(content, config, item.id, "up"))
                      }
                    >
                      <ArrowUpIcon className="builder-icon builder-icon--sm" />
                    </IconButton>
                    <IconButton
                      label={`Move ${item.heading} down`}
                      disabled={disabled || item.hidden || index === items.length - 1}
                      onClick={() =>
                        applyConfiguration(moveLayoutSection(content, config, item.id, "down"))
                      }
                    >
                      <ArrowDownIcon className="builder-icon builder-icon--sm" />
                    </IconButton>
                    <button
                      type="button"
                      className="builder-button builder-button--ghost builder-button--small"
                      disabled={disabled}
                      onClick={() => startRename(item)}
                    >
                      Rename
                    </button>
                    <button
                      type="button"
                      className="builder-button builder-button--ghost builder-button--small"
                      disabled={disabled}
                      aria-pressed={item.hidden}
                      onClick={() => applyConfiguration(toggleSectionHidden(content, config, item.id))}
                    >
                      {item.hidden ? "Show" : "Hide"}
                    </button>
                    {item.kind === "combined" ? (
                      <button
                        type="button"
                        className="builder-button builder-button--ghost builder-button--small"
                        disabled={disabled}
                        onClick={() =>
                          applyConfiguration(splitCombinedSection(content, config, item.id))
                        }
                      >
                        Split
                      </button>
                    ) : null}
                  </div>
                ) : null}
              </div>

              {item.kind === "combined" ? (
                <details className="builder-layout__entries">
                  <summary>
                    Arrange entries in “{item.heading}” ({item.combo.entry_order.length})
                  </summary>
                  {item.combo.entry_order.length > 0 ? (
                    <ol className="builder-layout__entry-list">
                      {item.combo.entry_order.map((ref, entryIndex) => (
                        <li
                          key={`${ref.section_id}:${ref.entry_id}`}
                          className="builder-layout__entry"
                        >
                          <span className="builder-layout__entry-label">
                            <span className="builder-layout__entry-section">
                              {resolveSectionHeading(content, config, ref.section_id)}
                            </span>
                            {entryDisplayLabel(content, ref.section_id, ref.entry_id)}
                          </span>
                          <div className="builder-layout__entry-actions">
                            <IconButton
                              label={`Move combined entry ${entryIndex + 1} up`}
                              disabled={disabled || item.hidden || entryIndex === 0}
                              onClick={() =>
                                applyConfiguration(
                                  moveCombinedEntry(content, config, item.id, entryIndex, "up"),
                                )
                              }
                            >
                              <ArrowUpIcon className="builder-icon builder-icon--sm" />
                            </IconButton>
                            <IconButton
                              label={`Move combined entry ${entryIndex + 1} down`}
                              disabled={
                                disabled ||
                                item.hidden ||
                                entryIndex === item.combo.entry_order.length - 1
                              }
                              onClick={() =>
                                applyConfiguration(
                                  moveCombinedEntry(content, config, item.id, entryIndex, "down"),
                                )
                              }
                            >
                              <ArrowDownIcon className="builder-icon builder-icon--sm" />
                            </IconButton>
                          </div>
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="builder-empty">
                      No entries yet. Entries added to the member sections appear here in order.
                    </p>
                  )}
                </details>
              ) : null}
            </li>
          )
        })}
      </ul>

      <dialog
        ref={combineDialogRef}
        className="builder-dialog builder-dialog--combine"
        aria-labelledby="combine-heading"
        onClose={() => setCombineOpen(false)}
        onClick={(event) => {
          if (event.target === combineDialogRef.current) setCombineOpen(false)
        }}
      >
        <form
          className="builder-dialog__body"
          onSubmit={(event) => {
            event.preventDefault()
            submitCombine()
          }}
        >
          <header className="builder-dialog__header">
            <p className="builder-dialog__kicker">Section layout</p>
            <h3 id="combine-heading" className="builder-dialog__title">
              Combine sections
            </h3>
            <p className="builder-dialog__description">
              Group two or more entry-based sections under one heading. Entries keep their
              original section identity and order; splitting restores the sections.
            </p>
          </header>

          <fieldset className="builder-check-list">
            <legend className="builder-list-editor__label">Choose sections</legend>
            {candidates.map((candidate) => {
              const checked = selected.includes(candidate.id)
              return (
                <label
                  key={candidate.id}
                  className={clsx(
                    "builder-check-list__item",
                    checked && "builder-check-list__item--checked",
                  )}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={disabled}
                    onChange={() => toggleCandidate(candidate.id)}
                  />
                  <span className="builder-check-list__label">{candidate.heading}</span>
                  <span className="builder-check-list__meta">
                    {candidate.entryCount} {candidate.entryCount === 1 ? "entry" : "entries"}
                  </span>
                </label>
              )
            })}
          </fieldset>

          <div className="builder-field">
            <label className="builder-field__label" htmlFor="combine-heading-input">
              Combined heading
            </label>
            <input
              id="combine-heading-input"
              className="builder-input"
              type="text"
              value={combineHeading}
              maxLength={120}
              disabled={disabled}
              placeholder="e.g. Education & Experience"
              aria-invalid={Boolean(combineError) || undefined}
              aria-describedby={combineError ? "combine-error" : "combine-heading-hint"}
              onChange={(event) => {
                setCombineHeading(event.target.value)
                setHeadingTouched(true)
                setCombineError(null)
              }}
            />
            <p id="combine-heading-hint" className="builder-field__hint">
              Suggested from the selected sections until you edit it. Up to 100 characters.
            </p>
          </div>

          {combineError ? (
            <p id="combine-error" className="builder-notice builder-notice--error" role="alert">
              <WarningIcon className="builder-icon builder-icon--sm" />
              <span>{combineError}</span>
            </p>
          ) : null}

          <div className="builder-dialog__actions">
            <button
              type="button"
              className="builder-button builder-button--secondary"
              onClick={() => setCombineOpen(false)}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="builder-button builder-button--primary"
              disabled={disabled || selected.length < 2}
            >
              Combine {selected.length >= 2 ? `${selected.length} sections` : "sections"}
            </button>
          </div>
        </form>
      </dialog>
    </section>
  )
}
