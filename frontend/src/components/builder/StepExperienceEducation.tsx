import {
  createEducationEntry,
  createExperienceEntry,
  createInternshipEntry,
} from "@/lib/builder/constants"
import { moveInList, setContentList } from "@/lib/builder/draft"
import { entryDisplayLabel } from "@/lib/builder/sections"
import type { EducationEntry, ExperienceEntry, OriginalContent } from "@/lib/builder/types"
import { BulletListEditor, EntryCard, StringListEditor, Subsection } from "./Entries"
import { CheckboxField, TextAreaField, TextField } from "./Fields"
import type { StepProps } from "./stepTypes"

type ListKey = "education" | "experience" | "internships"

export function StepExperienceEducation({ draft, errors, update, token, disabled }: StepProps) {
  const content = draft.original_content

  const setList = <K extends ListKey>(
    key: K,
    items: OriginalContent[K],
    options?: { immediate?: boolean },
  ) => {
    update((current) => setContentList<K>(current, key, items), options)
  }

  const patchItem = <K extends ListKey>(
    key: K,
    index: number,
    patch: Partial<OriginalContent[K][number]>,
    options?: { immediate?: boolean },
  ) => {
    update((current) => {
      const items = current.original_content[key].map((item, itemIndex) =>
        itemIndex === index ? { ...item, ...patch } : item,
      ) as OriginalContent[K]
      return setContentList(current, key, items)
    }, options)
  }

  const addItem = <K extends ListKey>(key: K, item: OriginalContent[K][number]) => {
    setList<K>(key, [...content[key], item] as OriginalContent[K], { immediate: true })
  }

  const removeItem = <K extends ListKey>(key: K, index: number) => {
    setList<K>(
      key,
      content[key].filter((_, itemIndex) => itemIndex !== index) as OriginalContent[K],
      { immediate: true },
    )
  }

  const moveItem = <K extends ListKey>(key: K, index: number, direction: -1 | 1) => {
    const moved = moveInList([...content[key]], index, direction)
    setList<K>(key, moved as unknown as OriginalContent[K], { immediate: true })
  }

  return (
    <div className="builder-step">
      <Subsection
        id="education-section"
        title="Education"
        description="Degrees, diplomas and coursework. Dates use the YYYY-MM format."
        count={content.education.length}
        addLabel="Add education"
        onAdd={() => addItem("education", createEducationEntry())}
        addDisabled={disabled}
        emptyText="No education added yet. Add a degree if it belongs on this resume."
        isEmpty={content.education.length === 0}
      >
        {content.education.length > 0 ? (
          <div className="builder-entries">
            {content.education.map((entry, index) => {
              const prefix = `original_content.education.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={
                    entry.institution.trim() || entry.degree.trim() || `Education entry ${index + 1}`
                  }
                  subtitle={entryDisplayLabel(content, "education", entry.id)}
                  removeLabel={`Remove education entry ${index + 1}`}
                  onRemove={() => removeItem("education", index)}
                  onMoveUp={() => moveItem("education", index, -1)}
                  onMoveDown={() => moveItem("education", index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.education.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`edu-${index}-institution`}
                      label="Institution"
                      value={entry.institution}
                      onChange={(value) => patchItem("education", index, { institution: value })}
                      placeholder="Indian Institute of Technology"
                      maxLength={200}
                      disabled={disabled}
                      historyKey="education.institution"
                      token={token}
                    />
                    <TextField
                      id={`edu-${index}-location`}
                      label="Location"
                      value={entry.location}
                      onChange={(value) => patchItem("education", index, { location: value })}
                      placeholder="Mumbai, India"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="education.location"
                      token={token}
                    />
                    <TextField
                      id={`edu-${index}-degree`}
                      label="Degree"
                      value={entry.degree}
                      onChange={(value) => patchItem("education", index, { degree: value })}
                      placeholder="B.Tech"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="education.degree"
                      token={token}
                    />
                    <TextField
                      id={`edu-${index}-specialization`}
                      label="Specialization"
                      value={entry.specialization}
                      onChange={(value) =>
                        patchItem("education", index, { specialization: value })
                      }
                      placeholder="Computer Science"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="education.specialization"
                      token={token}
                    />
                    <TextField
                      id={`edu-${index}-start`}
                      label="Start date"
                      type="month"
                      value={entry.start_date}
                      onChange={(value) => patchItem("education", index, { start_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.start_date`]}
                      hint="YYYY-MM"
                    />
                    <TextField
                      id={`edu-${index}-end`}
                      label="End date"
                      type="month"
                      value={entry.end_date}
                      onChange={(value) => patchItem("education", index, { end_date: value })}
                      disabled={disabled || entry.currently_pursuing}
                      error={errors[`${prefix}.end_date`]}
                      hint="YYYY-MM"
                    />
                    <CheckboxField
                      id={`edu-${index}-pursuing`}
                      label="Currently pursuing"
                      checked={entry.currently_pursuing}
                      disabled={disabled}
                      onChange={(checked) =>
                        patchItem(
                          "education",
                          index,
                          checked
                            ? ({ currently_pursuing: true, end_date: "" } as Partial<EducationEntry>)
                            : ({ currently_pursuing: false } as Partial<EducationEntry>),
                          { immediate: true },
                        )
                      }
                      hint="Clears the end date while enabled."
                    />
                    <TextField
                      id={`edu-${index}-grade`}
                      label="Grade / GPA"
                      value={entry.grade}
                      onChange={(value) => patchItem("education", index, { grade: value })}
                      placeholder="8.7 / 10 or 3.9 / 4.0"
                      maxLength={100}
                      disabled={disabled}
                    />
                    <TextAreaField
                      id={`edu-${index}-coursework`}
                      label="Relevant coursework"
                      value={entry.relevant_coursework}
                      onChange={(value) =>
                        patchItem("education", index, { relevant_coursework: value })
                      }
                      maxLength={2000}
                      rows={2}
                      disabled={disabled}
                      className="builder-field--span-2"
                    />
                    <TextAreaField
                      id={`edu-${index}-details`}
                      label="Additional details"
                      value={entry.additional_details}
                      onChange={(value) =>
                        patchItem("education", index, { additional_details: value })
                      }
                      maxLength={2000}
                      rows={2}
                      disabled={disabled}
                      className="builder-field--span-2"
                    />
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="experience-section"
        title="Experience"
        description="Full-time, part-time, contract and freelance roles. Use bullets for impact and achievements."
        count={content.experience.length}
        addLabel="Add experience"
        onAdd={() => addItem("experience", createExperienceEntry())}
        addDisabled={disabled}
        emptyText="No experience added yet. Projects and internships can carry a fresher resume."
        isEmpty={content.experience.length === 0}
      >
        {content.experience.length > 0 ? (
          <div className="builder-entries">
            {content.experience.map((entry, index) => {
              const prefix = `original_content.experience.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={
                    entry.job_title.trim() ||
                    entry.company.trim() ||
                    `Experience entry ${index + 1}`
                  }
                  subtitle={entryDisplayLabel(content, "experience", entry.id)}
                  removeLabel={`Remove experience entry ${index + 1}`}
                  onRemove={() => removeItem("experience", index)}
                  onMoveUp={() => moveItem("experience", index, -1)}
                  onMoveDown={() => moveItem("experience", index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.experience.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`exp-${index}-company`}
                      label="Company"
                      value={entry.company}
                      onChange={(value) => patchItem("experience", index, { company: value })}
                      placeholder="Acme Corp"
                      maxLength={200}
                      disabled={disabled}
                      historyKey="experience.company"
                      token={token}
                    />
                    <TextField
                      id={`exp-${index}-title`}
                      label="Job title"
                      value={entry.job_title}
                      onChange={(value) => patchItem("experience", index, { job_title: value })}
                      placeholder="Software Engineer"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="experience.job_title"
                      token={token}
                    />
                    <TextField
                      id={`exp-${index}-type`}
                      label="Employment type"
                      value={entry.employment_type}
                      onChange={(value) =>
                        patchItem("experience", index, { employment_type: value })
                      }
                      placeholder="Full-time"
                      maxLength={100}
                      disabled={disabled}
                      historyKey="experience.employment_type"
                      token={token}
                      hint="Full-time, Part-time, Contract, Internship, Freelance…"
                    />
                    <TextField
                      id={`exp-${index}-location`}
                      label="Location"
                      value={entry.location}
                      onChange={(value) => patchItem("experience", index, { location: value })}
                      placeholder="Remote / Bengaluru"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="experience.location"
                      token={token}
                    />
                    <TextField
                      id={`exp-${index}-start`}
                      label="Start date"
                      type="month"
                      value={entry.start_date}
                      onChange={(value) => patchItem("experience", index, { start_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.start_date`]}
                      hint="YYYY-MM"
                    />
                    <TextField
                      id={`exp-${index}-end`}
                      label="End date"
                      type="month"
                      value={entry.end_date}
                      onChange={(value) => patchItem("experience", index, { end_date: value })}
                      disabled={disabled || entry.currently_working}
                      error={errors[`${prefix}.end_date`]}
                      hint="YYYY-MM"
                    />
                    <CheckboxField
                      id={`exp-${index}-working`}
                      label="Currently working here"
                      checked={entry.currently_working}
                      disabled={disabled}
                      onChange={(checked) =>
                        patchItem(
                          "experience",
                          index,
                          checked
                            ? ({ currently_working: true, end_date: "" } as Partial<ExperienceEntry>)
                            : ({ currently_working: false } as Partial<ExperienceEntry>),
                          { immediate: true },
                        )
                      }
                      hint="Clears the end date while enabled."
                    />
                    <StringListEditor
                      idPrefix={`exp-${index}-tech`}
                      label="Technologies"
                      values={entry.technologies}
                      onChange={(items, options) =>
                        patchItem("experience", index, { technologies: items }, options)
                      }
                      errors={errors}
                      errorPrefix={`${prefix}.technologies`}
                      disabled={disabled}
                      addPlaceholder="e.g. Python"
                      addLabel="Add technology"
                      hint="Add one technology at a time. Duplicates are not saved."
                    />
                    <div className="builder-field--span-2 builder-stack">
                      <BulletListEditor
                        idPrefix={`exp-${index}-description`}
                        label="Description"
                        bullets={entry.description}
                        onChange={(items, options) =>
                          patchItem("experience", index, { description: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.description`}
                        disabled={disabled}
                        addLabel="Add description bullet"
                      />
                      <BulletListEditor
                        idPrefix={`exp-${index}-achievements`}
                        label="Achievements"
                        bullets={entry.achievements}
                        onChange={(items, options) =>
                          patchItem("experience", index, { achievements: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.achievements`}
                        disabled={disabled}
                        addLabel="Add achievement bullet"
                      />
                    </div>
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>

      <Subsection
        id="internships-section"
        title="Internships"
        description="Short-term roles and internships. Add technologies and bullets to show scope."
        count={content.internships.length}
        addLabel="Add internship"
        onAdd={() => addItem("internships", createInternshipEntry())}
        addDisabled={disabled}
        emptyText="No internships added yet."
        isEmpty={content.internships.length === 0}
      >
        {content.internships.length > 0 ? (
          <div className="builder-entries">
            {content.internships.map((entry, index) => {
              const prefix = `original_content.internships.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={
                    entry.role.trim() ||
                    entry.organization.trim() ||
                    `Internship entry ${index + 1}`
                  }
                  subtitle={entryDisplayLabel(content, "internships", entry.id)}
                  removeLabel={`Remove internship entry ${index + 1}`}
                  onRemove={() => removeItem("internships", index)}
                  onMoveUp={() => moveItem("internships", index, -1)}
                  onMoveDown={() => moveItem("internships", index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < content.internships.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`int-${index}-organization`}
                      label="Organization"
                      value={entry.organization}
                      onChange={(value) =>
                        patchItem("internships", index, { organization: value })
                      }
                      placeholder="Acme Labs"
                      maxLength={200}
                      disabled={disabled}
                      historyKey="internships.organization"
                      token={token}
                    />
                    <TextField
                      id={`int-${index}-role`}
                      label="Role"
                      value={entry.role}
                      onChange={(value) => patchItem("internships", index, { role: value })}
                      placeholder="Data Science Intern"
                      maxLength={150}
                      disabled={disabled}
                      historyKey="internships.role"
                      token={token}
                    />
                    <TextField
                      id={`int-${index}-duration`}
                      label="Duration"
                      value={entry.duration}
                      onChange={(value) => patchItem("internships", index, { duration: value })}
                      placeholder="10 weeks"
                      maxLength={100}
                      disabled={disabled}
                    />
                    <TextField
                      id={`int-${index}-start`}
                      label="Start date"
                      type="month"
                      value={entry.start_date}
                      onChange={(value) => patchItem("internships", index, { start_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.start_date`]}
                      hint="YYYY-MM"
                    />
                    <TextField
                      id={`int-${index}-end`}
                      label="End date"
                      type="month"
                      value={entry.end_date}
                      onChange={(value) => patchItem("internships", index, { end_date: value })}
                      disabled={disabled}
                      error={errors[`${prefix}.end_date`]}
                      hint="YYYY-MM"
                    />
                    <StringListEditor
                      idPrefix={`int-${index}-tech`}
                      label="Technologies"
                      values={entry.technologies}
                      onChange={(items, options) =>
                        patchItem("internships", index, { technologies: items }, options)
                      }
                      errors={errors}
                      errorPrefix={`${prefix}.technologies`}
                      disabled={disabled}
                      addPlaceholder="e.g. SQL"
                      addLabel="Add technology"
                    />
                    <div className="builder-field--span-2 builder-stack">
                      <BulletListEditor
                        idPrefix={`int-${index}-description`}
                        label="Description"
                        bullets={entry.description}
                        onChange={(items, options) =>
                          patchItem("internships", index, { description: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.description`}
                        disabled={disabled}
                        addLabel="Add description bullet"
                      />
                      <BulletListEditor
                        idPrefix={`int-${index}-achievements`}
                        label="Achievements"
                        bullets={entry.achievements}
                        onChange={(items, options) =>
                          patchItem("internships", index, { achievements: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.achievements`}
                        disabled={disabled}
                        addLabel="Add achievement bullet"
                      />
                    </div>
                  </div>
                </EntryCard>
              )
            })}
          </div>
        ) : null}
      </Subsection>
    </div>
  )
}
