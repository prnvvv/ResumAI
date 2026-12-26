import type { BuilderStepId } from "./constants"
import type { Bullet, FieldErrors, ResumeDraftState } from "./types"

export const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
export const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/
export const HEX_COLOR_PATTERN = /^#[0-9A-Fa-f]{6}$/
export const DOI_PATTERN = /^10\.\d{4,9}\/\S+$/

export function isValidHttpUrl(value: string): boolean {
  const trimmed = value.trim()
  if (!trimmed || /\s/.test(trimmed)) return false
  try {
    const parsed = new URL(trimmed)
    return (parsed.protocol === "http:" || parsed.protocol === "https:") && parsed.hostname.length > 0
  } catch {
    return false
  }
}

export function isValidMonth(value: string): boolean {
  return MONTH_PATTERN.test(value)
}

export function isValidHexColor(value: string): boolean {
  return HEX_COLOR_PATTERN.test(value)
}

export function isValidDoiOrUrl(value: string): boolean {
  return DOI_PATTERN.test(value) || isValidHttpUrl(value)
}

function validateBulletText(errors: FieldErrors, key: string, bullets: readonly Bullet[], label: string) {
  bullets.forEach((bullet, index) => {
    if (bullet.text.length > 1000) {
      errors[`${key}.${index}.text`] = `${label} must be 1000 characters or fewer.`
    }
  })
}

function validateTechnologies(errors: FieldErrors, key: string, values: readonly string[]) {
  const cleaned = values.map((value) => value.trim())
  if (cleaned.some((value) => value.length === 0)) {
    errors[key] = "Technologies must contain non-empty values."
    return
  }
  if (cleaned.some((value) => value.length > 100)) {
    errors[key] = "Each technology must be 100 characters or fewer."
    return
  }
  if (new Set(cleaned).size !== cleaned.length) {
    errors[key] = "Technologies must not contain duplicates."
  }
}

type DateRangeOptions = {
  currently?: boolean
  currentlyMessage?: string
}

function validateStartEnd(
  errors: FieldErrors,
  prefix: string,
  startDate: string,
  endDate: string,
  options: DateRangeOptions = {},
) {
  if (startDate && !isValidMonth(startDate)) {
    errors[`${prefix}.start_date`] = "Start date must use the YYYY-MM format."
  }
  if (endDate && !isValidMonth(endDate)) {
    errors[`${prefix}.end_date`] = "End date must use the YYYY-MM format."
  }
  if (options.currently && endDate) {
    errors[`${prefix}.end_date`] =
      options.currentlyMessage ?? "Clear the end date while this entry is marked as current."
    return
  }
  if (
    startDate &&
    endDate &&
    isValidMonth(startDate) &&
    isValidMonth(endDate) &&
    endDate < startDate
  ) {
    errors[`${prefix}.end_date`] = "End date must be on or after the start date."
  }
}

function validateOptionalUrl(errors: FieldErrors, key: string, value: string) {
  const trimmed = value.trim()
  if (trimmed && !isValidHttpUrl(trimmed)) {
    errors[key] = "Enter a valid URL beginning with http:// or https://."
  }
}

export function validateDraft(draft: ResumeDraftState): FieldErrors {
  const errors: FieldErrors = {}
  const name = draft.resume_name.trim()
  if (!name) {
    errors.resume_name = "Resume name is required."
  } else if (name.length > 200) {
    errors.resume_name = "Resume name must be 200 characters or fewer."
  }

  const preferences = draft.preferences
  if (preferences.resume_purpose === "other" && !preferences.custom_purpose.trim()) {
    errors["preferences.custom_purpose"] = "Describe the custom resume purpose."
  } else if (preferences.custom_purpose.trim().length > 100) {
    errors["preferences.custom_purpose"] = "Custom purpose must be 100 characters or fewer."
  }
  const colorKeys = ["primary", "heading", "body", "sidebar_background"] as const
  for (const colorKey of colorKeys) {
    const value = preferences.colors[colorKey]
    if (!isValidHexColor(value)) {
      errors[`preferences.colors.${colorKey}`] =
        "Enter a colour as a 6-digit HEX value such as #1E3A5F."
    }
  }

  const content = draft.original_content
  const personal = content.personal_info

  const emailKey = "original_content.personal_info.email"
  const email = personal.email.trim()
  if (email && (email.length > 254 || !EMAIL_PATTERN.test(email))) {
    errors[emailKey] = "Enter a valid email address."
  }
  for (const field of ["linkedin_url", "github_url", "portfolio_url", "website_url"] as const) {
    validateOptionalUrl(errors, `original_content.personal_info.${field}`, personal[field])
  }
  personal.other_links.forEach((link, index) => {
    validateOptionalUrl(
      errors,
      `original_content.personal_info.other_links.${index}.url`,
      link.url,
    )
  })

  content.education.forEach((entry, index) => {
    const prefix = `original_content.education.${index}`
    validateStartEnd(errors, prefix, entry.start_date, entry.end_date, {
      currently: entry.currently_pursuing,
      currentlyMessage: "Clear the end date when currently pursuing.",
    })
  })

  content.experience.forEach((entry, index) => {
    const prefix = `original_content.experience.${index}`
    validateStartEnd(errors, prefix, entry.start_date, entry.end_date, {
      currently: entry.currently_working,
      currentlyMessage: "Clear the end date when currently working.",
    })
    validateTechnologies(errors, `${prefix}.technologies`, entry.technologies)
    validateBulletText(errors, `${prefix}.description`, entry.description, "Description")
    validateBulletText(errors, `${prefix}.achievements`, entry.achievements, "Achievements")
  })

  content.internships.forEach((entry, index) => {
    const prefix = `original_content.internships.${index}`
    validateStartEnd(errors, prefix, entry.start_date, entry.end_date)
    validateTechnologies(errors, `${prefix}.technologies`, entry.technologies)
    validateBulletText(errors, `${prefix}.description`, entry.description, "Description")
    validateBulletText(errors, `${prefix}.achievements`, entry.achievements, "Achievements")
  })

  content.projects.forEach((entry, index) => {
    const prefix = `original_content.projects.${index}`
    validateStartEnd(errors, prefix, entry.start_date, entry.end_date)
    validateOptionalUrl(errors, `${prefix}.project_url`, entry.project_url)
    validateOptionalUrl(errors, `${prefix}.github_url`, entry.github_url)
    validateTechnologies(errors, `${prefix}.technologies`, entry.technologies)
    validateBulletText(errors, `${prefix}.description`, entry.description, "Description")
    validateBulletText(errors, `${prefix}.contributions`, entry.contributions, "Contributions")
    validateBulletText(errors, `${prefix}.achievements`, entry.achievements, "Achievements")
  })

  content.certifications.forEach((entry, index) => {
    const prefix = `original_content.certifications.${index}`
    if (entry.issue_date && !isValidMonth(entry.issue_date)) {
      errors[`${prefix}.issue_date`] = "Enter the issue date as YYYY-MM."
    }
    if (entry.expiration_date && !isValidMonth(entry.expiration_date)) {
      errors[`${prefix}.expiration_date`] = "Enter the expiration date as YYYY-MM."
    }
    if (
      entry.issue_date &&
      entry.expiration_date &&
      isValidMonth(entry.issue_date) &&
      isValidMonth(entry.expiration_date) &&
      entry.expiration_date < entry.issue_date
    ) {
      errors[`${prefix}.expiration_date`] = "Expiration date must be on or after the issue date."
    }
    validateOptionalUrl(errors, `${prefix}.credential_url`, entry.credential_url)
  })

  content.achievements.forEach((entry, index) => {
    if (entry.date && !isValidMonth(entry.date)) {
      errors[`original_content.achievements.${index}.date`] = "Enter the date as YYYY-MM."
    }
  })

  content.leadership.forEach((entry, index) => {
    const prefix = `original_content.leadership.${index}`
    validateStartEnd(errors, prefix, entry.start_date, entry.end_date, {
      currently: entry.currently_active,
      currentlyMessage: "Clear the end date when currently active.",
    })
    validateBulletText(errors, `${prefix}.description`, entry.description, "Description")
    validateBulletText(errors, `${prefix}.contributions`, entry.contributions, "Contributions")
    validateBulletText(errors, `${prefix}.achievements`, entry.achievements, "Achievements")
  })

  content.publications.forEach((entry, index) => {
    const prefix = `original_content.publications.${index}`
    if (entry.publication_date && !isValidMonth(entry.publication_date)) {
      errors[`${prefix}.publication_date`] = "Enter the publication date as YYYY-MM."
    }
    if (entry.doi_url && !isValidDoiOrUrl(entry.doi_url)) {
      errors[`${prefix}.doi_url`] = "Enter a DOI (10.xxxx/...) or a valid http(s) URL."
    }
  })

  content.volunteer_experience.forEach((entry, index) => {
    const prefix = `original_content.volunteer_experience.${index}`
    validateStartEnd(errors, prefix, entry.start_date, entry.end_date)
    validateBulletText(errors, `${prefix}.description`, entry.description, "Description")
    validateBulletText(errors, `${prefix}.contributions`, entry.contributions, "Contributions")
  })

  content.custom_sections.forEach((section, sectionIndex) => {
    const sectionPrefix = `original_content.custom_sections.${sectionIndex}`
    const heading = section.heading.trim()
    if (!heading) {
      errors[`${sectionPrefix}.heading`] = "Enter a heading for this custom section."
    } else if (heading.length > 100) {
      errors[`${sectionPrefix}.heading`] = "Headings must be 100 characters or fewer."
    }
    section.entries.forEach((entry, entryIndex) => {
      const prefix = `${sectionPrefix}.entries.${entryIndex}`
      validateStartEnd(errors, prefix, entry.start_date, entry.end_date)
      entry.links.forEach((link, linkIndex) => {
        validateOptionalUrl(errors, `${prefix}.links.${linkIndex}.url`, link.url)
      })
      validateBulletText(errors, `${prefix}.bullets`, entry.bullets, "Bullets")
    })
  })

  draft.instructions.forEach((instruction, index) => {
    const text = instruction.text.trim()
    if (!text) {
      errors[`instructions.${index}.text`] = "Instruction text is required."
    } else if (text.length > 1000) {
      errors[`instructions.${index}.text`] = "Instructions must be 1000 characters or fewer."
    }
  })

  const configuration = draft.section_configuration
  configuration.combined_sections.forEach((combo, index) => {
    const prefix = `section_configuration.combined_sections.${index}`
    if (combo.section_ids.length < 2) {
      errors[prefix] = "A combined section needs at least two sections."
    }
    const heading = combo.heading.trim()
    if (!heading) {
      errors[`${prefix}.heading`] = "Enter a heading for the combined section."
    } else if (heading.length > 100) {
      errors[`${prefix}.heading`] = "Headings must be 100 characters or fewer."
    }
  })
  for (const [sectionId, heading] of Object.entries(configuration.custom_headings)) {
    if (heading.length > 100) {
      errors[`section_configuration.custom_headings.${sectionId}`] =
        "Headings must be 100 characters or fewer."
    }
  }

  if (draft.status === "ready_for_generation") {
    if (!personal.full_name.trim()) {
      errors["original_content.personal_info.full_name"] =
        "Full name is required before marking the resume ready."
    }
    if (!personal.email.trim() && !personal.phone.trim()) {
      errors[emailKey] =
        errors[emailKey] ?? "Add an email address or phone number before marking the resume ready."
    }
  }

  return errors
}

const STEP_PREFIXES: Record<BuilderStepId, readonly string[]> = {
  preferences: ["preferences"],
  personal: ["original_content.personal_info", "original_content.summary"],
  experience: [
    "original_content.education",
    "original_content.experience",
    "original_content.internships",
  ],
  projects: ["original_content.projects", "original_content.skills"],
  additional: [
    "original_content.certifications",
    "original_content.achievements",
    "original_content.leadership",
    "original_content.publications",
    "original_content.volunteer_experience",
    "original_content.languages",
    "original_content.interests",
    "original_content.references",
    "original_content.custom_sections",
  ],
  review: ["resume_name", "status", "instructions", "section_configuration", "body"],
}

function keyMatchesPrefix(key: string, prefix: string): boolean {
  return key === prefix || key.startsWith(`${prefix}.`)
}

export function stepForErrorKey(key: string): BuilderStepId {
  const order: BuilderStepId[] = [
    "preferences",
    "personal",
    "experience",
    "projects",
    "additional",
    "review",
  ]
  for (const stepId of order) {
    if (STEP_PREFIXES[stepId].some((prefix) => keyMatchesPrefix(key, prefix))) return stepId
  }
  return "review"
}

export function errorsForStep(errors: FieldErrors, stepId: BuilderStepId): Array<[string, string]> {
  return Object.entries(errors).filter(([key]) => stepForErrorKey(key) === stepId)
}

export function stepHasErrors(errors: FieldErrors, stepId: BuilderStepId): boolean {
  return Object.keys(errors).some((key) => stepForErrorKey(key) === stepId)
}

export function humanizeErrorKey(key: string): string {
  if (!key || key === "body") return "Request"
  const parts = key
    .replace(/^body\./, "")
    .replace(/^original_content\./, "")
    .split(".")
    .filter((part) => part.length > 0 && !/^\d+$/.test(part))
    .map((part) => {
      const words = part.replace(/_/g, " ")
      return words.charAt(0).toUpperCase() + words.slice(1)
    })
  return parts.length > 0 ? parts.join(" · ") : "Field"
}
