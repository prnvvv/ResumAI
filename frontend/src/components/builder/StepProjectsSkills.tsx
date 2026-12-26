import {
  SKILL_PROFICIENCY_OPTIONS,
  createProjectEntry,
  createSkillCategory,
  createSkillItem,
} from "@/lib/builder/constants"
import { moveInList, setContentList } from "@/lib/builder/draft"
import { entryDisplayLabel } from "@/lib/builder/sections"
import type {
  ProjectEntry,
  SkillCategory,
  SkillItem,
  SkillProficiency,
} from "@/lib/builder/types"
import { BulletListEditor, EntryCard, StringListEditor, Subsection } from "./Entries"
import { FieldFrame, IconButton, TextField, TrashButton } from "./Fields"
import { ArrowDownIcon, ArrowUpIcon } from "./icons"
import type { StepProps } from "./stepTypes"

export function StepProjectsSkills({ draft, errors, update, disabled }: StepProps) {
  const content = draft.original_content
  const projects = content.projects
  const skills = content.skills

  const patchProject = (
    index: number,
    patch: Partial<ProjectEntry>,
    options?: { immediate?: boolean },
  ) => {
    update(
      (current) =>
        setContentList(
          current,
          "projects",
          current.original_content.projects.map((item, itemIndex) =>
            itemIndex === index ? { ...item, ...patch } : item,
          ),
        ),
      options,
    )
  }

  const addProject = () => {
    update((current) => setContentList(current, "projects", [...current.original_content.projects, createProjectEntry()]), {
      immediate: true,
    })
  }

  const removeProject = (index: number) => {
    update(
      (current) =>
        setContentList(
          current,
          "projects",
          current.original_content.projects.filter((_, itemIndex) => itemIndex !== index),
        ),
      { immediate: true },
    )
  }

  const moveProject = (index: number, direction: -1 | 1) => {
    update(
      (current) =>
        setContentList(
          current,
          "projects",
          moveInList(current.original_content.projects, index, direction),
        ),
      { immediate: true },
    )
  }

  const setSkills = (items: SkillCategory[], options?: { immediate?: boolean }) => {
    update((current) => setContentList(current, "skills", items), options)
  }

  const patchCategory = (
    categoryIndex: number,
    patch: Partial<SkillCategory>,
    options?: { immediate?: boolean },
  ) => {
    update(
      (current) =>
        setContentList(
          current,
          "skills",
          current.original_content.skills.map((category, index) =>
            index === categoryIndex ? { ...category, ...patch } : category,
          ),
        ),
      options,
    )
  }

  const patchSkill = (
    categoryIndex: number,
    skillIndex: number,
    patch: Partial<SkillItem>,
  ) => {
    update((current) => {
      const categories = current.original_content.skills.map((category, index) => {
        if (index !== categoryIndex) return category
        return {
          ...category,
          skills: category.skills.map((skill, itemIndex) =>
            itemIndex === skillIndex ? { ...skill, ...patch } : skill,
          ),
        }
      })
      return setContentList(current, "skills", categories)
    })
  }

  return (
    <div className="builder-step">
      <Subsection
        id="projects-section"
        title="Projects"
        description="Personal, academic or open-source work. Show the problem, your contribution and the result."
        count={projects.length}
        addLabel="Add project"
        onAdd={addProject}
        addDisabled={disabled}
        emptyText="No projects added yet. Projects are useful for early-career and career-switch resumes."
        isEmpty={projects.length === 0}
      >
        {projects.length > 0 ? (
          <div className="builder-entries">
            {projects.map((entry, index) => {
              const prefix = `original_content.projects.${index}`
              return (
                <EntryCard
                  key={entry.id}
                  index={index}
                  title={entry.name.trim() || `Project ${index + 1}`}
                  subtitle={entryDisplayLabel(content, "projects", entry.id)}
                  removeLabel={`Remove project ${index + 1}`}
                  onRemove={() => removeProject(index)}
                  onMoveUp={() => moveProject(index, -1)}
                  onMoveDown={() => moveProject(index, 1)}
                  canMoveUp={index > 0}
                  canMoveDown={index < projects.length - 1}
                >
                  <div className="builder-grid builder-grid--2">
                    <TextField
                      id={`proj-${index}-name`}
                      label="Project name"
                      value={entry.name}
                      onChange={(value) => patchProject(index, { name: value })}
                      placeholder="ResumAI"
                      maxLength={200}
                      disabled={disabled}
                    />
                    <TextField
                      id={`proj-${index}-url`}
                      label="Project URL"
                      type="url"
                      value={entry.project_url}
                      onChange={(value) => patchProject(index, { project_url: value })}
                      placeholder="https://project.example.com"
                      maxLength={500}
                      disabled={disabled}
                      error={errors[`${prefix}.project_url`]}
                    />
                    <TextField
                      id={`proj-${index}-github`}
                      label="Repository URL"
                      type="url"
                      value={entry.github_url}
                      onChange={(value) => patchProject(index, { github_url: value })}
                      placeholder="https://github.com/username/project"
                      maxLength={500}
                      disabled={disabled}
                      error={errors[`${prefix}.github_url`]}
                    />
                    <div className="builder-grid builder-grid--2 builder-grid--tight">
                      <TextField
                        id={`proj-${index}-start`}
                        label="Start date"
                        type="month"
                        value={entry.start_date}
                        onChange={(value) => patchProject(index, { start_date: value })}
                        disabled={disabled}
                        error={errors[`${prefix}.start_date`]}
                        hint="YYYY-MM"
                      />
                      <TextField
                        id={`proj-${index}-end`}
                        label="End date"
                        type="month"
                        value={entry.end_date}
                        onChange={(value) => patchProject(index, { end_date: value })}
                        disabled={disabled}
                        error={errors[`${prefix}.end_date`]}
                        hint="YYYY-MM"
                      />
                    </div>
                    <StringListEditor
                      idPrefix={`proj-${index}-tech`}
                      label="Technologies"
                      values={entry.technologies}
                      onChange={(items, options) =>
                        patchProject(index, { technologies: items }, options)
                      }
                      errors={errors}
                      errorPrefix={`${prefix}.technologies`}
                      disabled={disabled}
                      addPlaceholder="e.g. React"
                      addLabel="Add technology"
                    />
                    <div className="builder-field--span-2 builder-stack">
                      <BulletListEditor
                        idPrefix={`proj-${index}-description`}
                        label="Description"
                        bullets={entry.description}
                        onChange={(items, options) =>
                          patchProject(index, { description: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.description`}
                        disabled={disabled}
                        addLabel="Add description bullet"
                      />
                      <BulletListEditor
                        idPrefix={`proj-${index}-contributions`}
                        label="Contributions"
                        bullets={entry.contributions}
                        onChange={(items, options) =>
                          patchProject(index, { contributions: items }, options)
                        }
                        errors={errors}
                        errorPrefix={`${prefix}.contributions`}
                        disabled={disabled}
                        addLabel="Add contribution bullet"
                      />
                      <BulletListEditor
                        idPrefix={`proj-${index}-achievements`}
                        label="Achievements"
                        bullets={entry.achievements}
                        onChange={(items, options) =>
                          patchProject(index, { achievements: items }, options)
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
        id="skills-section"
        title="Skills"
        description="Group skills by category such as Languages, Frameworks, Tools or Cloud. Keep names short and specific."
        count={skills.length}
        addLabel="Add skill category"
        onAdd={() => setSkills([...skills, createSkillCategory()], { immediate: true })}
        addDisabled={disabled}
        emptyText="No skills added yet. Add a category, then list skills inside it."
        isEmpty={skills.length === 0}
      >
        {skills.length > 0 ? (
          <div className="builder-entries">
            {skills.map((category, categoryIndex) => (
              <EntryCard
                key={category.id}
                index={categoryIndex}
                title={category.name.trim() || `Skill category ${categoryIndex + 1}`}
                subtitle={`${category.skills.length} ${category.skills.length === 1 ? "skill" : "skills"}`}
                removeLabel={`Remove skill category ${categoryIndex + 1}`}
                onRemove={() => setSkills(skills.filter((_, index) => index !== categoryIndex), { immediate: true })}
                onMoveUp={() =>
                  setSkills(moveInList(skills, categoryIndex, -1), { immediate: true })
                }
                onMoveDown={() =>
                  setSkills(moveInList(skills, categoryIndex, 1), { immediate: true })
                }
                canMoveUp={categoryIndex > 0}
                canMoveDown={categoryIndex < skills.length - 1}
              >
                <div className="builder-stack">
                  <TextField
                    id={`skill-cat-${categoryIndex}-name`}
                    label="Category name"
                    value={category.name}
                    onChange={(value) => patchCategory(categoryIndex, { name: value })}
                    placeholder="Languages, Frameworks, Tools…"
                    maxLength={100}
                    disabled={disabled}
                  />
                  {category.skills.length > 0 ? (
                    <ul className="builder-skill-list">
                      {category.skills.map((skill, skillIndex) => (
                        <li key={skill.id} className="builder-skill-row">
                          <FieldFrame
                            id={`skill-${categoryIndex}-${skillIndex}-name`}
                            label={`Skill ${skillIndex + 1}`}
                            className="builder-skill-row__name"
                          >
                            <input
                              id={`skill-${categoryIndex}-${skillIndex}-name`}
                              className="builder-input"
                              type="text"
                              value={skill.name}
                              placeholder="e.g. TypeScript"
                              maxLength={100}
                              disabled={disabled}
                              onChange={(event) =>
                                patchSkill(categoryIndex, skillIndex, { name: event.target.value })
                              }
                            />
                          </FieldFrame>
                          <FieldFrame
                            id={`skill-${categoryIndex}-${skillIndex}-level`}
                            label="Proficiency"
                            className="builder-skill-row__level"
                          >
                            <span className="builder-select">
                              <select
                                id={`skill-${categoryIndex}-${skillIndex}-level`}
                                className="builder-input builder-select__control"
                                value={skill.proficiency}
                                disabled={disabled}
                                onChange={(event) =>
                                  patchSkill(categoryIndex, skillIndex, {
                                    proficiency: event.target.value as SkillProficiency,
                                  })
                                }
                              >
                                {SKILL_PROFICIENCY_OPTIONS.map((option) => (
                                  <option key={option.value} value={option.value}>
                                    {option.label}
                                  </option>
                                ))}
                              </select>
                            </span>
                          </FieldFrame>
                          <div className="builder-skill-row__actions">
                            <IconButton
                              label={`Move skill ${skillIndex + 1} up`}
                              disabled={disabled || skillIndex === 0}
                              onClick={() =>
                                patchCategory(
                                  categoryIndex,
                                  { skills: moveInList(category.skills, skillIndex, -1) },
                                  { immediate: true },
                                )
                              }
                            >
                              <ArrowUpIcon className="builder-icon builder-icon--sm" />
                            </IconButton>
                            <IconButton
                              label={`Move skill ${skillIndex + 1} down`}
                              disabled={disabled || skillIndex === category.skills.length - 1}
                              onClick={() =>
                                patchCategory(
                                  categoryIndex,
                                  { skills: moveInList(category.skills, skillIndex, 1) },
                                  { immediate: true },
                                )
                              }
                            >
                              <ArrowDownIcon className="builder-icon builder-icon--sm" />
                            </IconButton>
                            <TrashButton
                              label={`Remove skill ${skillIndex + 1}`}
                              tone="danger"
                              disabled={disabled}
                              onClick={() =>
                                patchCategory(
                                  categoryIndex,
                                  {
                                    skills: category.skills.filter(
                                      (_, itemIndex) => itemIndex !== skillIndex,
                                    ),
                                  },
                                  { immediate: true },
                                )
                              }
                            />
                          </div>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  <div>
                    <button
                      type="button"
                      className="builder-button builder-button--ghost builder-button--small"
                      disabled={disabled || category.skills.length >= 200}
                      onClick={() =>
                        patchCategory(
                          categoryIndex,
                          { skills: [...category.skills, createSkillItem()] },
                          { immediate: true },
                        )
                      }
                    >
                      Add skill
                    </button>
                  </div>
                </div>
              </EntryCard>
            ))}
          </div>
        ) : null}
      </Subsection>
    </div>
  )
}
