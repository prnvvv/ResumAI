import type {
  ColorPalette,
  ColorPreferences,
  CustomSectionEntry,
  EducationEntry,
  ExperienceEntry,
  InternshipEntry,
  OriginalContent,
  ProjectEntry,
  ResumeDraftState,
  ResumePreferences,
  SectionConfiguration,
  SkillCategory,
  SkillItem,
  Bullet,
} from "./types"

export type Option = { value: string; label: string }

export const DEFAULT_SECTION_ORDER = [
  "personal_info",
  "summary",
  "education",
  "experience",
  "internships",
  "projects",
  "skills",
  "certifications",
  "achievements",
  "leadership",
  "publications",
  "volunteer",
  "languages",
  "interests",
  "references",
] as const

export type BuiltInSectionId = (typeof DEFAULT_SECTION_ORDER)[number]

export const BUILT_IN_SECTION_IDS: readonly string[] = DEFAULT_SECTION_ORDER

export const DEFAULT_SECTION_HEADINGS: Record<BuiltInSectionId, string> = {
  personal_info: "Personal Information",
  summary: "Professional Summary",
  education: "Education",
  experience: "Experience",
  internships: "Internships",
  projects: "Projects",
  skills: "Skills",
  certifications: "Certifications",
  achievements: "Achievements",
  leadership: "Leadership & Activities",
  publications: "Publications",
  volunteer: "Volunteer Experience",
  languages: "Languages",
  interests: "Interests",
  references: "References",
}

/** Built-in sections that hold entries and can be merged into a combined section. */
export const COMBINABLE_BUILTIN_SECTIONS: readonly string[] = [
  "education",
  "experience",
  "internships",
  "projects",
  "certifications",
  "achievements",
  "leadership",
  "publications",
  "volunteer",
  "languages",
  "interests",
  "references",
]

export const BUILDER_STEPS = [
  {
    id: "preferences",
    label: "Preferences",
    shortLabel: "Preferences",
    kicker: "Step 1 of 6",
    title: "Target role and resume format",
    description:
      "Tell us what this resume is for and how it should look. These preferences travel with your resume as structured data.",
  },
  {
    id: "personal",
    label: "Personal Information",
    shortLabel: "Personal",
    kicker: "Step 2 of 6",
    title: "Personal information and summary",
    description:
      "Your name, contact details, links and a short summary. Drafts can stay partial until you mark the resume ready.",
  },
  {
    id: "experience",
    label: "Experience & Education",
    shortLabel: "Experience",
    kicker: "Step 3 of 6",
    title: "Education, experience and internships",
    description:
      "Add every degree, role and internship you want available. Use bullets for details and achievements.",
  },
  {
    id: "projects",
    label: "Projects & Skills",
    shortLabel: "Projects",
    kicker: "Step 4 of 6",
    title: "Projects and skills",
    description:
      "Capture project details, technologies you used, and your skills grouped by category.",
  },
  {
    id: "additional",
    label: "Additional Sections",
    shortLabel: "Additional",
    kicker: "Step 5 of 6",
    title: "Certifications, achievements and more",
    description:
      "Add supporting sections such as certifications, leadership, publications, volunteering, languages and custom sections.",
  },
  {
    id: "review",
    label: "Review & Save",
    shortLabel: "Review",
    kicker: "Step 6 of 6",
    title: "Review, arrange and save versions",
    description:
      "Reorder, rename, hide or combine sections, review your completeness, and create named version snapshots.",
  },
] as const

export type BuilderStepId = (typeof BUILDER_STEPS)[number]["id"]

export const RESUME_PURPOSE_OPTIONS: Option[] = [
  { value: "general_professional", label: "General professional" },
  { value: "software_engineering", label: "Software engineering" },
  { value: "it_technology", label: "IT & technology" },
  { value: "data_science_analytics", label: "Data science & analytics" },
  { value: "business_management", label: "Business & management" },
  { value: "academic_research", label: "Academic research" },
  { value: "internship", label: "Internship" },
  { value: "fresher_entry_level", label: "Fresher / entry level" },
  { value: "career_transition", label: "Career transition" },
  { value: "creative_design", label: "Creative & design" },
  { value: "other", label: "Other (describe below)" },
]

export const PAGE_COUNT_OPTIONS: Option[] = [
  { value: "1", label: "1 page" },
  { value: "2", label: "2 pages" },
  { value: "3", label: "3 pages" },
  { value: "flexible", label: "Flexible" },
]

export const PAGE_SIZE_OPTIONS: Option[] = [
  { value: "A4", label: "A4" },
  { value: "US_Letter", label: "US Letter" },
]

export const ORIENTATION_OPTIONS: Option[] = [
  { value: "portrait", label: "Portrait" },
  { value: "landscape", label: "Landscape" },
]

export const LAYOUT_OPTIONS: Option[] = [
  { value: "single_column", label: "Single column" },
  { value: "double_column", label: "Double column" },
]

export const DENSITY_OPTIONS: Option[] = [
  { value: "compact", label: "Compact" },
  { value: "normal", label: "Normal" },
  { value: "spacious", label: "Spacious" },
]

export const MARGIN_OPTIONS: Option[] = [
  { value: "narrow", label: "Narrow" },
  { value: "normal", label: "Normal" },
  { value: "wide", label: "Wide" },
]

export const FONT_OPTIONS: Option[] = [
  { value: "Inter", label: "Inter" },
  { value: "Arial", label: "Arial" },
  { value: "Helvetica", label: "Helvetica" },
  { value: "Lato", label: "Lato" },
  { value: "Roboto", label: "Roboto" },
  { value: "Times New Roman", label: "Times New Roman" },
  { value: "Source Sans Pro", label: "Source Sans Pro" },
  { value: "Garamond", label: "Garamond" },
]

export const FONT_SIZE_OPTIONS: Option[] = [
  { value: "compact", label: "Compact" },
  { value: "standard", label: "Standard" },
  { value: "large", label: "Large" },
]

export const HEADING_STYLE_OPTIONS: Option[] = [
  { value: "bold", label: "Bold" },
  { value: "uppercase", label: "Uppercase" },
  { value: "minimal", label: "Minimal" },
]

export const NAME_DISPLAY_STYLE_OPTIONS: Option[] = [
  { value: "large", label: "Large" },
  { value: "medium", label: "Medium" },
  { value: "small", label: "Small" },
]

export const PALETTE_COLORS: Record<Exclude<ColorPalette, "custom">, ColorPreferences> = {
  black_white: {
    palette: "black_white",
    primary: "#111111",
    heading: "#111111",
    body: "#222222",
    sidebar_background: "#F2F2F2",
  },
  navy_blue: {
    palette: "navy_blue",
    primary: "#1B2A4A",
    heading: "#14213D",
    body: "#2B2B2B",
    sidebar_background: "#E8EDF5",
  },
  dark_grey: {
    palette: "dark_grey",
    primary: "#333333",
    heading: "#1F1F1F",
    body: "#2E2E2E",
    sidebar_background: "#EFEFEF",
  },
  forest_green: {
    palette: "forest_green",
    primary: "#1F4D3A",
    heading: "#143A2A",
    body: "#2A2A2A",
    sidebar_background: "#EAF3EE",
  },
  burgundy: {
    palette: "burgundy",
    primary: "#5A1E2C",
    heading: "#3F1520",
    body: "#2B2B2B",
    sidebar_background: "#F4E9EC",
  },
  professional_blue: {
    palette: "professional_blue",
    primary: "#1E3A5F",
    heading: "#222222",
    body: "#333333",
    sidebar_background: "#EEF2F7",
  },
}

export const PALETTE_OPTIONS: Option[] = [
  { value: "professional_blue", label: "Professional blue" },
  { value: "black_white", label: "Black & white" },
  { value: "navy_blue", label: "Navy blue" },
  { value: "dark_grey", label: "Dark grey" },
  { value: "forest_green", label: "Forest green" },
  { value: "burgundy", label: "Burgundy" },
  { value: "custom", label: "Custom colors" },
]

export const SKILL_PROFICIENCY_OPTIONS: Option[] = [
  { value: "", label: "Not specified" },
  { value: "beginner", label: "Beginner" },
  { value: "intermediate", label: "Intermediate" },
  { value: "advanced", label: "Advanced" },
  { value: "expert", label: "Expert" },
]

export const EMPLOYMENT_TYPE_SUGGESTIONS = [
  "Full-time",
  "Part-time",
  "Contract",
  "Internship",
  "Freelance",
  "Volunteer",
]

/** Field keys eligible for the user's private input-suggestion history. */
export const INPUT_HISTORY_FIELD_KEYS = [
  "preferences.target_role",
  "preferences.target_company",
  "preferences.target_industry",
  "personal_info.professional_title",
  "personal_info.location",
  "education.institution",
  "education.degree",
  "education.specialization",
  "education.location",
  "experience.company",
  "experience.job_title",
  "experience.employment_type",
  "experience.location",
  "internships.organization",
  "internships.role",
  "projects.technologies",
  "certifications.organization",
  "achievements.organization",
  "leadership.organization",
  "leadership.position",
  "publications.journal",
  "volunteer.organization",
  "volunteer.role",
  "languages.language",
  "custom_sections.organization",
] as const

export type InputHistoryFieldKey = (typeof INPUT_HISTORY_FIELD_KEYS)[number]

export const IMMEDIATE_OPTIONS = { immediate: true } as const

export function newId(): string {
  const cryptoApi = globalThis.crypto
  if (cryptoApi && typeof cryptoApi.randomUUID === "function") {
    return cryptoApi.randomUUID()
  }
  return `id_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`
}

export function newCustomSectionId(existing: readonly string[] = []): string {
  let candidate = ""
  do {
    candidate = `custom_${newId().replace(/[^A-Za-z0-9_-]/g, "").slice(0, 14)}`
  } while (existing.includes(candidate))
  return candidate
}

export function newCombinedSectionId(existing: readonly string[] = []): string {
  let candidate = ""
  do {
    candidate = `combo_${newId().replace(/[^A-Za-z0-9_-]/g, "").slice(0, 14)}`
  } while (existing.includes(candidate))
  return candidate
}

export function createEmptyPreferences(): ResumePreferences {
  return {
    page_count: 1,
    page_size: "A4",
    orientation: "portrait",
    layout: "single_column",
    sidebar_enabled: false,
    density: "normal",
    margin: "normal",
    font: "Inter",
    font_size: "standard",
    heading_style: "bold",
    name_display_style: "large",
    colors: {
      palette: "professional_blue",
      primary: "#1E3A5F",
      heading: "#222222",
      body: "#333333",
      sidebar_background: "#EEF2F7",
    },
    resume_purpose: "general_professional",
    custom_purpose: "",
    target_role: "",
    target_industry: "",
    target_company: "",
    job_description: "",
  }
}

export function createEmptyOriginalContent(): OriginalContent {
  return {
    personal_info: {
      full_name: "",
      professional_title: "",
      email: "",
      phone: "",
      location: "",
      linkedin_url: "",
      github_url: "",
      portfolio_url: "",
      website_url: "",
      other_links: [],
    },
    summary: {
      summary: "",
      additional_context: "",
    },
    education: [],
    experience: [],
    internships: [],
    projects: [],
    skills: [],
    certifications: [],
    achievements: [],
    leadership: [],
    publications: [],
    volunteer_experience: [],
    languages: [],
    interests: [],
    references: [],
    custom_sections: [],
  }
}

export function createDefaultSectionConfiguration(): SectionConfiguration {
  return {
    section_order: [...DEFAULT_SECTION_ORDER],
    hidden_sections: [],
    custom_headings: {},
    combined_sections: [],
  }
}

export function createEmptyResumeDraft(resumeName = "Untitled resume"): ResumeDraftState {
  return {
    resume_name: resumeName,
    status: "draft",
    preferences: createEmptyPreferences(),
    instructions: [],
    original_content: createEmptyOriginalContent(),
    section_configuration: createDefaultSectionConfiguration(),
  }
}

export function createEducationEntry(): EducationEntry {
  return {
    id: newId(),
    institution: "",
    degree: "",
    specialization: "",
    start_date: "",
    end_date: "",
    currently_pursuing: false,
    grade: "",
    location: "",
    relevant_coursework: "",
    additional_details: "",
  }
}

export function createExperienceEntry(): ExperienceEntry {
  return {
    id: newId(),
    company: "",
    job_title: "",
    employment_type: "",
    location: "",
    start_date: "",
    end_date: "",
    currently_working: false,
    description: [],
    achievements: [],
    technologies: [],
  }
}

export function createInternshipEntry(): InternshipEntry {
  return {
    id: newId(),
    organization: "",
    role: "",
    duration: "",
    start_date: "",
    end_date: "",
    description: [],
    achievements: [],
    technologies: [],
  }
}

export function createProjectEntry(): ProjectEntry {
  return {
    id: newId(),
    name: "",
    description: [],
    technologies: [],
    project_url: "",
    github_url: "",
    start_date: "",
    end_date: "",
    contributions: [],
    achievements: [],
  }
}

export function createSkillCategory(): SkillCategory {
  return { id: newId(), name: "", skills: [] }
}

export function createSkillItem(): SkillItem {
  return { id: newId(), name: "", proficiency: "" }
}

export function createAchievementEntry() {
  return {
    id: newId(),
    title: "",
    description: "",
    organization: "",
    date: "",
    additional_details: "",
  }
}

export function createCertificationEntry() {
  return {
    id: newId(),
    name: "",
    organization: "",
    issue_date: "",
    expiration_date: "",
    credential_id: "",
    credential_url: "",
  }
}

export function createLeadershipEntry() {
  return {
    id: newId(),
    organization: "",
    position: "",
    start_date: "",
    end_date: "",
    currently_active: false,
    description: [],
    contributions: [],
    achievements: [],
  }
}

export function createPublicationEntry() {
  return {
    id: newId(),
    title: "",
    authors: "",
    journal: "",
    publication_date: "",
    doi_url: "",
    description: "",
  }
}

export function createVolunteerEntry() {
  return {
    id: newId(),
    organization: "",
    role: "",
    duration: "",
    start_date: "",
    end_date: "",
    description: [],
    contributions: [],
  }
}

export function createLanguageEntry() {
  return { id: newId(), language: "", proficiency: "" }
}

export function createInterestEntry() {
  return { id: newId(), name: "" }
}

export function createReferenceEntry() {
  return { id: newId(), name: "", designation: "", organization: "", contact_details: "" }
}

export function createCustomSectionEntry(): CustomSectionEntry {
  return {
    id: newId(),
    title: "",
    description: "",
    organization: "",
    start_date: "",
    end_date: "",
    links: [],
    bullets: [],
  }
}

export function createBullet(text = ""): Bullet {
  return { id: newId(), text }
}

export function createLinkItem() {
  return { id: newId(), label: "", url: "" }
}

export function createInstructionItem(text: string) {
  return { id: newId(), text }
}
