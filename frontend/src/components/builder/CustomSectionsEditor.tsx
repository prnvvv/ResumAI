import { createCustomSectionEntry } from "@/lib/builder/constants"
import { moveInList } from "@/lib/builder/draft"
import {
  addCustomSection,
  removeCustomSection,
} from "@/lib/builder/sections"
import type {
  CustomSection,
  CustomSectionEntry,
  LinkItem,
} from "@/lib/builder/types"
import { BulletListEditor, EntryCard, LinksEditor, Subsection } from "./Entries"
import { TextAreaField, TextField } from "./Fields"
import type { StepProps } from "./stepTypes"

export function CustomSectionsEditor({ draft, errors, update, token, disabled }: StepProps) {
  const sections = draft.original_content.custom_sections

  const patchSection = (
    sectionIndex: number,
    patch: Partial<CustomSection>,
    options?: { immediate?: boolean },
  ) => {
    update(
      (current) => ({
        ...current,
        original_content: {
          ...current.original_content,
          custom_sections: current.original_content.custom_sections.map((section, index) =>
            index === sectionIndex ? { ...section, ...patch } : section,
          ),
        },
      }),
      options,
    )
  }

  const patchEntry = (
    sectionIndex: number,
    entryIndex: number,
    patch: Partial<CustomSectionEntry>,
    options?: { immediate?: boolean },
  ) => {
    update(
      (current) => ({
        ...current,
        original_content: {
          ...current.original_content,
          custom_sections: current.original_content.custom_sections.map((section, index) =>
            index !== sectionIndex
              ? section
              : {
                  ...section,
                  entries: section.entries.map((entry, itemIndex) =>
                    itemIndex === entryIndex ? { ...entry, ...patch } : entry,
                  ),
                },
          ),
        },
      }),
      options,
    )
  }

  const addEntry = (sectionIndex: number) => {
    update(
      (current) => ({
        ...current,
        original_content: {
          ...current.original_content,
          custom_sections: current.original_content.custom_sections.map((section, index) =>
            index === sectionIndex
              ? { ...section, entries: [...section.entries, createCustomSectionEntry()] }
              : section,
          ),
        },
      }),
      { immediate: true },
    )
  }

  const removeEntry = (sectionIndex: number, entryIndex: number) => {
    update(
      (current) => ({
        ...current,
        original_content: {
          ...current.original_content,
          custom_sections: current.original_content.custom_sections.map((section, index) =>
            index === sectionIndex
              ? {
                  ...section,
                  entries: section.entries.filter((_, itemIndex) => itemIndex !== entryIndex),
                }
              : section,
          ),
        },
      }),
      { immediate: true },
    )
  }

  const moveEntry = (sectionIndex: number, entryIndex: number, direction: -1 | 1) => {
    update(
      (current) => ({
        ...current,
        original_content: {
          ...current.original_content,
          custom_sections: current.original_content.custom_sections.map((section, index) =>
            index === sectionIndex
              ? { ...section, entries: moveInList(section.entries, entryIndex, direction) }
              : section,
          ),
        },
      }),
      { immediate: true },
    )
  }

  const addSection = () => {
    update(
      (current) => {
        const result = addCustomSection(current.original_content, current.section_configuration)
        return {
          ...current,
          original_content: result.content,
          section_configuration: result.configuration,
        }
      },
      { immediate: true },
    )
  }

  const removeSection = (section: CustomSection) => {
    const confirmed =
      section.entries.length === 0 ||
      window.confirm(
        `Remove "${section.heading}" and its ${section.entries.length} ${
          section.entries.length === 1 ? "entry" : "entries"
        }? This cannot be undone, though earlier saved versions stay available.`,
      )
    if (!confirmed) return
    update(
      (current) => {
        const result = removeCustomSection(
          current.original_content,
          current.section_configuration,
          section.id,
        )
        return {
          ...current,
          original_content: result.content,
          section_configuration: result.configuration,
        }
      },
      { immediate: true },
    )
  }

  return (
    <Subsection
      id="custom-sections-section"
      title="Custom sections"
      description="Add sections that do not fit the built-ins, such as patents, speaking, or coursework projects."
      count={sections.length}
      addLabel="Add custom section"
      onAdd={addSection}
      addDisabled={disabled || sections.length >= 50}
      emptyText="No custom sections added yet."
      isEmpty={sections.length === 0}
    >
      {sections.length > 0 ? (
        <div className="builder-entries">
          {sections.map((section, sectionIndex) => {
            const sectionPrefix = `original_content.custom_sections.${sectionIndex}`
            return (
              <article key={section.id} className="builder-custom-section">
                <header className="builder-custom-section__header">
                  <div>
                    <p className="builder-custom-section__kicker">
                      Custom section {sectionIndex + 1}
                    </p>
                    <h4 className="builder-custom-section__title">
                      {section.heading.trim() || "Untitled custom section"}
                    </h4>
                  </div>
                  <button
                    type="button"
                    className="builder-button builder-button--ghost builder-button--small builder-button--danger"
                    disabled={disabled}
                    onClick={() => removeSection(section)}
                  >
                    Remove section
                  </button>
                </header>
                <div className="builder-grid builder-grid--2">
                  <TextField
                    id={`custom-${sectionIndex}-heading`}
                    label="Section heading"
                    value={section.heading}
                    onChange={(value) => patchSection(sectionIndex, { heading: value })}
                    maxLength={100}
                    required
                    disabled={disabled}
                    error={errors[`${sectionPrefix}.heading`]}
                  />
                  <TextAreaField
                    id={`custom-${sectionIndex}-description`}
                    label="Section description"
                    value={section.description}
                    onChange={(value) => patchSection(sectionIndex, { description: value })}
                    maxLength={1000}
                    rows={2}
                    disabled={disabled}
                    error={errors[`${sectionPrefix}.description`]}
                  />
                </div>

                <div className="builder-custom-section__entries">
                  <div className="builder-custom-section__entries-head">
                    <p className="builder-list-editor__label">
                      Entries
                      <span className="builder-subsection__count">{section.entries.length}</span>
                    </p>
                    <button
                      type="button"
                      className="builder-button builder-button--secondary builder-button--small"
                      disabled={disabled || section.entries.length >= 50}
                      onClick={() => addEntry(sectionIndex)}
                    >
                      Add entry
                    </button>
                  </div>
                  {section.entries.length === 0 ? (
                    <p className="builder-empty">
                      No entries yet. Add one if this section needs details; the heading alone is
                      valid too.
                    </p>
                  ) : (
                    <div className="builder-entries">
                      {section.entries.map((entry, entryIndex) => {
                        const entryPrefix = `${sectionPrefix}.entries.${entryIndex}`
                        const setLinks = (
                          links: LinkItem[],
                          options?: { immediate?: boolean },
                        ) => patchEntry(sectionIndex, entryIndex, { links }, options)
                        return (
                          <EntryCard
                            key={entry.id}
                            index={entryIndex}
                            title={entry.title.trim() || `Custom entry ${entryIndex + 1}`}
                            subtitle={entry.organization.trim() || undefined}
                            removeLabel={`Remove custom entry ${entryIndex + 1}`}
                            onRemove={() => removeEntry(sectionIndex, entryIndex)}
                            onMoveUp={() => moveEntry(sectionIndex, entryIndex, -1)}
                            onMoveDown={() => moveEntry(sectionIndex, entryIndex, 1)}
                            canMoveUp={entryIndex > 0}
                            canMoveDown={entryIndex < section.entries.length - 1}
                          >
                            <div className="builder-grid builder-grid--2">
                              <TextField
                                id={`custom-${sectionIndex}-${entryIndex}-title`}
                                label="Title"
                                value={entry.title}
                                onChange={(value) =>
                                  patchEntry(sectionIndex, entryIndex, { title: value })
                                }
                                maxLength={200}
                                disabled={disabled}
                              />
                              <TextField
                                id={`custom-${sectionIndex}-${entryIndex}-organization`}
                                label="Organization"
                                value={entry.organization}
                                onChange={(value) =>
                                  patchEntry(sectionIndex, entryIndex, { organization: value })
                                }
                                maxLength={200}
                                disabled={disabled}
                                historyKey="custom_sections.organization"
                                token={token}
                              />
                              <TextField
                                id={`custom-${sectionIndex}-${entryIndex}-start`}
                                label="Start date"
                                type="month"
                                value={entry.start_date}
                                onChange={(value) =>
                                  patchEntry(sectionIndex, entryIndex, { start_date: value })
                                }
                                disabled={disabled}
                                error={errors[`${entryPrefix}.start_date`]}
                                hint="YYYY-MM"
                              />
                              <TextField
                                id={`custom-${sectionIndex}-${entryIndex}-end`}
                                label="End date"
                                type="month"
                                value={entry.end_date}
                                onChange={(value) =>
                                  patchEntry(sectionIndex, entryIndex, { end_date: value })
                                }
                                disabled={disabled}
                                error={errors[`${entryPrefix}.end_date`]}
                                hint="YYYY-MM"
                              />
                              <TextAreaField
                                id={`custom-${sectionIndex}-${entryIndex}-description`}
                                label="Description"
                                value={entry.description}
                                onChange={(value) =>
                                  patchEntry(sectionIndex, entryIndex, { description: value })
                                }
                                maxLength={3000}
                                rows={3}
                                disabled={disabled}
                                className="builder-field--span-2"
                              />
                              <div className="builder-field--span-2 builder-stack">
                                <LinksEditor
                                  idPrefix={`custom-${sectionIndex}-${entryIndex}-links`}
                                  links={entry.links}
                                  onChange={setLinks}
                                  errors={errors}
                                  errorPrefix={`${entryPrefix}.links`}
                                  disabled={disabled}
                                />
                                <BulletListEditor
                                  idPrefix={`custom-${sectionIndex}-${entryIndex}-bullets`}
                                  label="Bullets"
                                  bullets={entry.bullets}
                                  onChange={(items, options) =>
                                    patchEntry(
                                      sectionIndex,
                                      entryIndex,
                                      { bullets: items },
                                      options,
                                    )
                                  }
                                  errors={errors}
                                  errorPrefix={`${entryPrefix}.bullets`}
                                  disabled={disabled}
                                />
                              </div>
                            </div>
                          </EntryCard>
                        )
                      })}
                    </div>
                  )}
                </div>
              </article>
            )
          })}
        </div>
      ) : null}
    </Subsection>
  )
}
