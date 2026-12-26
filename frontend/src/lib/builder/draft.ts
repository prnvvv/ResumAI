import { createEmptyOriginalContent, createEmptyPreferences, createDefaultSectionConfiguration } from "./constants"
import type {
  OriginalContent,
  ResumeCreateRequest,
  ResumeDataResponse,
  ResumeDraftState,
  ResumeSnapshot,
  ResumeUpdateRequest,
} from "./types"

export type ListContentKey = Exclude<keyof OriginalContent, "personal_info" | "summary">

export function toDraftState(
  data: ResumeDataResponse | ResumeSnapshot,
): ResumeDraftState {
  return {
    resume_name: data.resume_name,
    status: data.status === "archived" ? "draft" : data.status,
    preferences: data.preferences,
    instructions: data.instructions,
    original_content: data.original_content,
    section_configuration: data.section_configuration,
  }
}

export function toUpdatePayload(
  draft: ResumeDraftState,
  meta: { expectedRevision: number; createVersion?: boolean; changeSummary?: string },
): ResumeUpdateRequest {
  const payload: ResumeUpdateRequest = {
    resume_name: draft.resume_name,
    status: draft.status,
    preferences: draft.preferences,
    instructions: draft.instructions,
    original_content: draft.original_content,
    section_configuration: draft.section_configuration,
    expected_revision_number: meta.expectedRevision,
    create_version: Boolean(meta.createVersion),
  }
  const summary = meta.changeSummary?.trim()
  if (summary) payload.change_summary = summary
  return payload
}

export function toCreateRequest(resumeName: string): ResumeCreateRequest {
  return {
    resume_name: resumeName.trim(),
    status: "draft",
    preferences: createEmptyPreferences(),
    instructions: [],
    original_content: createEmptyOriginalContent(),
    section_configuration: createDefaultSectionConfiguration(),
  }
}

export function setContentList<K extends ListContentKey>(
  draft: ResumeDraftState,
  key: K,
  items: OriginalContent[K],
): ResumeDraftState {
  return {
    ...draft,
    original_content: { ...draft.original_content, [key]: items },
  }
}

export function moveInList<T>(items: readonly T[], index: number, direction: -1 | 1): T[] {
  const next = [...items]
  const target = index + direction
  if (index < 0 || index >= next.length || target < 0 || target >= next.length) return next
  const current = next[index]
  next[index] = next[target]
  next[target] = current
  return next
}

export function removeFromList<T>(items: readonly T[], index: number): T[] {
  if (index < 0 || index >= items.length) return [...items]
  return items.filter((_, itemIndex) => itemIndex !== index)
}

export function replaceInList<T>(items: readonly T[], index: number, value: T): T[] {
  if (index < 0 || index >= items.length) return [...items]
  return items.map((item, itemIndex) => (itemIndex === index ? value : item))
}
