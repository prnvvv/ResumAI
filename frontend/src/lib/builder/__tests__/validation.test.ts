import { describe, expect, it } from "vitest"
import {
  createEmptyOriginalContent,
  createEmptyPreferences,
  createEmptyResumeDraft,
  createEducationEntry,
  createExperienceEntry,
  createInstructionItem,
  createProjectEntry,
  createCustomSectionEntry,
} from "@/lib/builder/constants"
import type { ResumeDraftState } from "@/lib/builder/types"
import {
  errorsForStep,
  humanizeErrorKey,
  isValidDoiOrUrl,
  isValidHexColor,
  isValidHttpUrl,
  isValidMonth,
  stepForErrorKey,
  stepHasErrors,
  validateDraft,
} from "@/lib/builder/validation"

function draftWith(overrides: Partial<ResumeDraftState>): ResumeDraftState {
  return {
    ...createEmptyResumeDraft("My resume"),
    ...overrides,
    preferences: { ...createEmptyPreferences(), ...(overrides.preferences ?? {}) },
    original_content: {
      ...createEmptyOriginalContent(),
      ...(overrides.original_content ?? {}),
    },
  }
}

describe("validation primitives", () => {
  it("validates http(s) urls only", () => {
    expect(isValidHttpUrl("https://example.com")).toBe(true)
    expect(isValidHttpUrl("http://example.com/path?q=1")).toBe(true)
    expect(isValidHttpUrl("ftp://example.com")).toBe(false)
    expect(isValidHttpUrl("example.com")).toBe(false)
    expect(isValidHttpUrl("https://")).toBe(false)
    expect(isValidHttpUrl("https://example.com/a b")).toBe(false)
    expect(isValidHttpUrl("")).toBe(false)
  })

  it("validates month, hex and doi formats", () => {
    expect(isValidMonth("2024-01")).toBe(true)
    expect(isValidMonth("2024-12")).toBe(true)
    expect(isValidMonth("2024-13")).toBe(false)
    expect(isValidMonth("2024-1")).toBe(false)
    expect(isValidHexColor("#1E3A5F")).toBe(true)
    expect(isValidHexColor("#12345G")).toBe(false)
    expect(isValidHexColor("1E3A5F")).toBe(false)
    expect(isValidDoiOrUrl("10.1000/xyz123")).toBe(true)
    expect(isValidDoiOrUrl("https://doi.org/10.1000/xyz123")).toBe(true)
    expect(isValidDoiOrUrl("not-a-link")).toBe(false)
  })
})

describe("validateDraft", () => {
  it("accepts an empty draft with a name", () => {
    expect(validateDraft(createEmptyResumeDraft("My resume"))).toEqual({})
  })

  it("requires a resume name within limits", () => {
    expect(validateDraft(createEmptyResumeDraft("   ")).resume_name).toBeTruthy()
    expect(validateDraft(createEmptyResumeDraft("x".repeat(201))).resume_name).toBeTruthy()
    expect(validateDraft(createEmptyResumeDraft("x".repeat(200))).resume_name).toBeUndefined()
  })

  it("checks custom purpose and hex colours", () => {
    const errors = validateDraft(
      draftWith({
        preferences: {
          ...createEmptyPreferences(),
          resume_purpose: "other",
          custom_purpose: "",
          colors: {
            palette: "custom",
            primary: "red",
            heading: "#222222",
            body: "#333333",
            sidebar_background: "#EEF2F7",
          },
        },
      }),
    )
    expect(errors["preferences.custom_purpose"]).toBeTruthy()
    expect(errors["preferences.colors.primary"]).toBeTruthy()
    expect(errors["preferences.colors.heading"]).toBeUndefined()
  })

  it("validates email, urls and other links", () => {
    const content = createEmptyOriginalContent()
    content.personal_info.email = "not-an-email"
    content.personal_info.github_url = "github.com/me"
    content.personal_info.other_links = [{ id: "l1", label: "Site", url: "ftp://bad" }]
    const errors = validateDraft(
      draftWith({ original_content: { ...content } }),
    )
    expect(errors["original_content.personal_info.email"]).toBeTruthy()
    expect(errors["original_content.personal_info.github_url"]).toBeTruthy()
    expect(errors["original_content.personal_info.other_links.0.url"]).toBeTruthy()
  })

  it("validates education dates including current study", () => {
    const content = createEmptyOriginalContent()
    const badRange = { ...createEducationEntry(), start_date: "2022-05", end_date: "2021-01" }
    const currentWithEnd = {
      ...createEducationEntry(),
      currently_pursuing: true,
      start_date: "2022-05",
      end_date: "2023-01",
    }
    content.education = [badRange, currentWithEnd]
    const errors = validateDraft(draftWith({ original_content: { ...content } }))
    expect(errors["original_content.education.0.end_date"]).toContain("after")
    expect(errors["original_content.education.1.end_date"]).toContain("currently pursuing")
  })

  it("validates experience dates, technologies and bullet lengths", () => {
    const content = createEmptyOriginalContent()
    content.experience = [
      {
        ...createExperienceEntry(),
        currently_working: true,
        end_date: "2025-01",
        technologies: ["React", " React "],
        description: [{ id: "b1", text: "x".repeat(1001) }],
      },
    ]
    const errors = validateDraft(draftWith({ original_content: { ...content } }))
    expect(errors["original_content.experience.0.end_date"]).toContain("currently working")
    expect(errors["original_content.experience.0.technologies"]).toContain("duplicates")
    expect(errors["original_content.experience.0.description.0.text"]).toContain("1000")
  })

  it("rejects empty and duplicate technologies", () => {
    const content = createEmptyOriginalContent()
    content.projects = [
      {
        ...createProjectEntry(),
        technologies: ["Python", ""],
        project_url: "project.dev",
      },
    ]
    const errors = validateDraft(draftWith({ original_content: { ...content } }))
    expect(errors["original_content.projects.0.technologies"]).toContain("non-empty")
    expect(errors["original_content.projects.0.project_url"]).toBeTruthy()
  })

  it("validates certifications, publications and custom sections", () => {
    const content = createEmptyOriginalContent()
    content.certifications = [
      {
        id: "c1",
        name: "Cert",
        organization: "",
        issue_date: "2024-06",
        expiration_date: "2024-01",
        credential_id: "",
        credential_url: "bad-url",
      },
    ]
    content.publications = [
      {
        id: "p1",
        title: "Paper",
        authors: "",
        journal: "",
        publication_date: "2024-99",
        doi_url: "not-a-doi",
        description: "",
      },
    ]
    const customEntry = {
      ...createCustomSectionEntry(),
      links: [{ id: "l", label: "Link", url: "bad-url" }],
      bullets: [{ id: "b", text: "y".repeat(1001) }],
    }
    content.custom_sections = [
      { id: "custom_a", heading: "  ", description: "", entries: [customEntry] },
    ]
    const errors = validateDraft(draftWith({ original_content: { ...content } }))
    expect(errors["original_content.certifications.0.expiration_date"]).toContain("after")
    expect(errors["original_content.certifications.0.credential_url"]).toBeTruthy()
    expect(errors["original_content.publications.0.publication_date"]).toBeTruthy()
    expect(errors["original_content.publications.0.doi_url"]).toBeTruthy()
    expect(errors["original_content.custom_sections.0.heading"]).toBeTruthy()
    expect(errors["original_content.custom_sections.0.entries.0.links.0.url"]).toBeTruthy()
    expect(errors["original_content.custom_sections.0.entries.0.bullets.0.text"]).toBeTruthy()
  })

  it("validates instructions and section configuration headings", () => {
    const draft = draftWith({ instructions: [createInstructionItem("  ")] })
    draft.section_configuration.combined_sections = [
      { id: "combo_1", heading: "", section_ids: ["education"], entry_order: [] },
    ]
    draft.section_configuration.custom_headings = { education: "x".repeat(101) }
    const errors = validateDraft(draft)
    expect(errors["instructions.0.text"]).toBeTruthy()
    expect(errors["section_configuration.combined_sections.0"].toString()).toContain("two")
    expect(errors["section_configuration.combined_sections.0.heading"]).toBeTruthy()
    expect(errors["section_configuration.custom_headings.education"]).toBeTruthy()
  })

  it("requires full name and contact only when ready for generation", () => {
    const draft = draftWith({ status: "ready_for_generation" })
    const errors = validateDraft(draft)
    expect(errors["original_content.personal_info.full_name"]).toBeTruthy()
    expect(errors["original_content.personal_info.email"]).toBeTruthy()

    const content = createEmptyOriginalContent()
    content.personal_info.full_name = "Ada Lovelace"
    content.personal_info.phone = "+44 20 7946 0958"
    expect(
      validateDraft(draftWith({ status: "ready_for_generation", original_content: content })),
    ).toEqual({})
  })
})

describe("error key routing", () => {
  it("maps prefixes to builder steps", () => {
    expect(stepForErrorKey("preferences.custom_purpose")).toBe("preferences")
    expect(stepForErrorKey("original_content.personal_info.email")).toBe("personal")
    expect(stepForErrorKey("original_content.summary.summary")).toBe("personal")
    expect(stepForErrorKey("original_content.education.0.end_date")).toBe("experience")
    expect(stepForErrorKey("original_content.projects.0.technologies")).toBe("projects")
    expect(stepForErrorKey("original_content.volunteer_experience.0.end_date")).toBe("additional")
    expect(stepForErrorKey("original_content.custom_sections.0.heading")).toBe("additional")
    expect(stepForErrorKey("resume_name")).toBe("review")
    expect(stepForErrorKey("body.instructions.0.text")).toBe("review")
    expect(stepForErrorKey("unknown.key")).toBe("review")
  })

  it("filters errors per step", () => {
    const errors = {
      resume_name: "Required",
      "preferences.custom_purpose": "Required",
      "original_content.education.0.start_date": "Bad",
      "original_content.experience.0.technologies": "Bad",
    }
    expect(errorsForStep(errors, "experience").length).toBe(2)
    expect(errorsForStep(errors, "preferences").length).toBe(1)
    expect(errorsForStep(errors, "review").length).toBe(1)
    expect(errorsForStep(errors, "projects").length).toBe(0)
    expect(stepHasErrors(errors, "additional")).toBe(false)
    expect(stepHasErrors(errors, "review")).toBe(true)
  })

  it("humanizes dotted keys for display", () => {
    expect(humanizeErrorKey("body.original_content.personal_info.email")).toBe(
      "Personal info · Email",
    )
    expect(humanizeErrorKey("original_content.education.0.end_date")).toBe("Education · End date")
    expect(humanizeErrorKey("")).toBe("Request")
    expect(humanizeErrorKey("body")).toBe("Request")
  })
})
