export type ResumeStatus = "draft" | "ready_for_generation" | "archived"
export type EditableResumeStatus = "draft" | "ready_for_generation"

export type PageCount = 1 | 2 | 3 | "flexible"
export type PageSize = "A4" | "US_Letter"
export type Orientation = "portrait" | "landscape"
export type ResumeLayout = "single_column" | "double_column"
export type Density = "compact" | "normal" | "spacious"
export type MarginStyle = "narrow" | "normal" | "wide"
export type SupportedFont =
  | "Inter"
  | "Arial"
  | "Helvetica"
  | "Lato"
  | "Roboto"
  | "Times New Roman"
  | "Source Sans Pro"
  | "Garamond"
export type FontSize = "compact" | "standard" | "large"
export type HeadingStyle = "bold" | "uppercase" | "minimal"
export type NameDisplayStyle = "large" | "medium" | "small"
export type ColorPalette =
  | "black_white"
  | "navy_blue"
  | "dark_grey"
  | "forest_green"
  | "burgundy"
  | "professional_blue"
  | "custom"
export type ResumePurpose =
  | "general_professional"
  | "software_engineering"
  | "it_technology"
  | "data_science_analytics"
  | "business_management"
  | "academic_research"
  | "internship"
  | "fresher_entry_level"
  | "career_transition"
  | "creative_design"
  | "other"

export interface ColorPreferences {
  palette: ColorPalette
  primary: string
  heading: string
  body: string
  sidebar_background: string
}

export interface ResumePreferences {
  page_count: PageCount
  page_size: PageSize
  orientation: Orientation
  layout: ResumeLayout
  sidebar_enabled: boolean
  density: Density
  margin: MarginStyle
  font: SupportedFont
  font_size: FontSize
  heading_style: HeadingStyle
  name_display_style: NameDisplayStyle
  colors: ColorPreferences
  resume_purpose: ResumePurpose
  custom_purpose: string
  target_role: string
  target_industry: string
  target_company: string
  job_description: string
}

export interface InstructionItem {
  id: string
  text: string
}

export interface Bullet {
  id: string
  text: string
}

export interface LinkItem {
  id: string
  label: string
  url: string
}

export interface PersonalInfo {
  full_name: string
  professional_title: string
  email: string
  phone: string
  location: string
  linkedin_url: string
  github_url: string
  portfolio_url: string
  website_url: string
  other_links: LinkItem[]
}

export interface SummaryContent {
  summary: string
  additional_context: string
}

export interface EducationEntry {
  id: string
  institution: string
  degree: string
  specialization: string
  start_date: string
  end_date: string
  currently_pursuing: boolean
  grade: string
  location: string
  relevant_coursework: string
  additional_details: string
}

export interface ExperienceEntry {
  id: string
  company: string
  job_title: string
  employment_type: string
  location: string
  start_date: string
  end_date: string
  currently_working: boolean
  description: Bullet[]
  achievements: Bullet[]
  technologies: string[]
}

export interface InternshipEntry {
  id: string
  organization: string
  role: string
  duration: string
  start_date: string
  end_date: string
  description: Bullet[]
  achievements: Bullet[]
  technologies: string[]
}

export interface ProjectEntry {
  id: string
  name: string
  description: Bullet[]
  technologies: string[]
  project_url: string
  github_url: string
  start_date: string
  end_date: string
  contributions: Bullet[]
  achievements: Bullet[]
}

export type SkillProficiency = "" | "beginner" | "intermediate" | "advanced" | "expert"

export interface SkillItem {
  id: string
  name: string
  proficiency: SkillProficiency
}

export interface SkillCategory {
  id: string
  name: string
  skills: SkillItem[]
}

export interface CertificationEntry {
  id: string
  name: string
  organization: string
  issue_date: string
  expiration_date: string
  credential_id: string
  credential_url: string
}

export interface AchievementEntry {
  id: string
  title: string
  description: string
  organization: string
  date: string
  additional_details: string
}

export interface LeadershipEntry {
  id: string
  organization: string
  position: string
  start_date: string
  end_date: string
  currently_active: boolean
  description: Bullet[]
  contributions: Bullet[]
  achievements: Bullet[]
}

export interface PublicationEntry {
  id: string
  title: string
  authors: string
  journal: string
  publication_date: string
  doi_url: string
  description: string
}

export interface VolunteerEntry {
  id: string
  organization: string
  role: string
  duration: string
  start_date: string
  end_date: string
  description: Bullet[]
  contributions: Bullet[]
}

export interface LanguageEntry {
  id: string
  language: string
  proficiency: string
}

export interface InterestEntry {
  id: string
  name: string
}

export interface ReferenceEntry {
  id: string
  name: string
  designation: string
  organization: string
  contact_details: string
}

export interface CustomSectionEntry {
  id: string
  title: string
  description: string
  organization: string
  start_date: string
  end_date: string
  links: LinkItem[]
  bullets: Bullet[]
}

export interface CustomSection {
  id: string
  heading: string
  description: string
  entries: CustomSectionEntry[]
}

export interface OriginalContent {
  personal_info: PersonalInfo
  summary: SummaryContent
  education: EducationEntry[]
  experience: ExperienceEntry[]
  internships: InternshipEntry[]
  projects: ProjectEntry[]
  skills: SkillCategory[]
  certifications: CertificationEntry[]
  achievements: AchievementEntry[]
  leadership: LeadershipEntry[]
  publications: PublicationEntry[]
  volunteer_experience: VolunteerEntry[]
  languages: LanguageEntry[]
  interests: InterestEntry[]
  references: ReferenceEntry[]
  custom_sections: CustomSection[]
}

export interface EntryRef {
  section_id: string
  entry_id: string
}

export interface CombinedSection {
  id: string
  heading: string
  section_ids: string[]
  entry_order: EntryRef[]
}

export interface SectionConfiguration {
  section_order: string[]
  hidden_sections: string[]
  custom_headings: Record<string, string>
  combined_sections: CombinedSection[]
}

export interface ResumeDraftState {
  resume_name: string
  status: EditableResumeStatus
  preferences: ResumePreferences
  instructions: InstructionItem[]
  original_content: OriginalContent
  section_configuration: SectionConfiguration
}

export interface ResumeCreateRequest {
  resume_name: string
  status?: EditableResumeStatus
  preferences?: ResumePreferences
  instructions?: InstructionItem[]
  original_content?: OriginalContent
  section_configuration?: SectionConfiguration
}

export interface ResumeUpdateRequest {
  resume_name?: string
  status?: ResumeStatus
  preferences?: ResumePreferences
  instructions?: InstructionItem[]
  original_content?: OriginalContent
  section_configuration?: SectionConfiguration
  expected_revision_number?: number
  create_version?: boolean
  change_summary?: string
}

export interface ResumeDataResponse {
  resume_id: string
  resume_name: string
  status: ResumeStatus
  preferences: ResumePreferences
  instructions: InstructionItem[]
  original_content: OriginalContent
  section_configuration: SectionConfiguration
  revision_number: number
  current_version_id: string | null
  current_version_number: number | null
  created_at: string
  updated_at: string
}

export interface ResumeListItem {
  resume_id: string
  resume_name: string
  status: ResumeStatus
  revision_number: number
  current_version_number: number | null
  created_at: string
  updated_at: string
}

export interface ResumeListResponse {
  items: ResumeListItem[]
  total: number
}

export interface ResumeVersionItem {
  version_id: string
  version_number: number
  change_summary: string | null
  created_at: string
}

export interface ResumeVersionListResponse {
  items: ResumeVersionItem[]
  total: number
}

export interface ResumeSnapshot {
  resume_name: string
  status: ResumeStatus
  preferences: ResumePreferences
  instructions: InstructionItem[]
  original_content: OriginalContent
  section_configuration: SectionConfiguration
}

export interface ResumeVersionDetail extends ResumeVersionItem {
  snapshot: ResumeSnapshot
}

export interface DuplicateResumeRequest {
  resume_name?: string
}

export interface RestoreVersionRequest {
  expected_revision_number?: number
}

export interface InputHistorySuggestion {
  id: string
  field_key: string
  value: string
  usage_count: number
  last_used_at: string
}

export interface InputHistoryListResponse {
  field_key: string
  suggestions: InputHistorySuggestion[]
}

export type FieldErrors = Record<string, string>
