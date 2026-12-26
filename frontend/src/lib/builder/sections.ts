import {
  COMBINABLE_BUILTIN_SECTIONS,
  DEFAULT_SECTION_HEADINGS,
  DEFAULT_SECTION_ORDER,
  newCombinedSectionId,
  newCustomSectionId,
} from "./constants"
import type {
  CombinedSection,
  CustomSection,
  EntryRef,
  OriginalContent,
  SectionConfiguration,
} from "./types"

export type SectionOperationResult =
  | { ok: true; content: OriginalContent; configuration: SectionConfiguration }
  | { ok: false; error: string }

export type LayoutPlainSection = {
  kind: "section"
  id: string
  heading: string
  hidden: boolean
  isCustom: boolean
  entryCount: number
  combinable: boolean
}

export type LayoutCombinedSection = {
  kind: "combined"
  id: string
  heading: string
  hidden: boolean
  isCustom: false
  combo: CombinedSection
}

export type LayoutItem = LayoutPlainSection | LayoutCombinedSection

export type CombinableCandidate = {
  id: string
  heading: string
  entryCount: number
}

export function knownSectionIds(content: OriginalContent): Set<string> {
  return new Set<string>([
    ...DEFAULT_SECTION_ORDER,
    ...content.custom_sections.map((section) => section.id),
  ])
}

export function isCombinableSection(content: OriginalContent, sectionId: string): boolean {
  if (COMBINABLE_BUILTIN_SECTIONS.includes(sectionId)) return true
  return content.custom_sections.some((section) => section.id === sectionId)
}

/** Entries currently stored in an entry-based section (original section ids only). */
export function sectionEntries(
  content: OriginalContent,
  sectionId: string,
): ReadonlyArray<{ id: string }> {
  switch (sectionId) {
    case "education":
      return content.education
    case "experience":
      return content.experience
    case "internships":
      return content.internships
    case "projects":
      return content.projects
    case "certifications":
      return content.certifications
    case "achievements":
      return content.achievements
    case "leadership":
      return content.leadership
    case "publications":
      return content.publications
    case "volunteer":
      return content.volunteer_experience
    case "languages":
      return content.languages
    case "interests":
      return content.interests
    case "references":
      return content.references
    default: {
      const custom = content.custom_sections.find((section) => section.id === sectionId)
      return custom ? custom.entries : []
    }
  }
}

export function sectionEntryCount(content: OriginalContent, sectionId: string): number {
  return sectionEntries(content, sectionId).length
}

function findEntryRecord(
  content: OriginalContent,
  sectionId: string,
  entryId: string,
): Record<string, unknown> | null {
  if (sectionId.startsWith("custom_")) {
    const custom = content.custom_sections.find((section) => section.id === sectionId)
    const entry = custom?.entries.find((item) => item.id === entryId)
    return entry ? (entry as unknown as Record<string, unknown>) : null
  }
  const entries = sectionEntries(content, sectionId)
  if (!entries.some((item) => item.id === entryId)) return null
  const record =
    (content as unknown as Record<string, unknown>)[
      sectionId === "volunteer" ? "volunteer_experience" : sectionId
    ] ?? null
  if (!Array.isArray(record)) return null
  const found = (record as Array<Record<string, unknown>>).find((item) => item?.id === entryId)
  return found ?? null
}

function asText(value: unknown): string {
  return typeof value === "string" ? value.trim() : ""
}

/** Short human label for an entry inside layout management and combined sections. */
export function entryDisplayLabel(
  content: OriginalContent,
  sectionId: string,
  entryId: string,
): string {
  const entry = findEntryRecord(content, sectionId, entryId)
  if (!entry) return "Untitled entry"
  const joined = (...parts: string[]) => parts.filter(Boolean).join(" · ")
  switch (sectionId) {
    case "education":
      return asText(entry.institution) || asText(entry.degree) || "Untitled education"
    case "experience":
      return joined(asText(entry.job_title), asText(entry.company)) || "Untitled experience"
    case "internships":
      return joined(asText(entry.role), asText(entry.organization)) || "Untitled internship"
    case "projects":
      return asText(entry.name) || "Untitled project"
    case "certifications":
      return asText(entry.name) || "Untitled certification"
    case "achievements":
      return asText(entry.title) || "Untitled achievement"
    case "leadership":
      return joined(asText(entry.position), asText(entry.organization)) || "Untitled leadership entry"
    case "publications":
      return asText(entry.title) || "Untitled publication"
    case "volunteer":
      return joined(asText(entry.role), asText(entry.organization)) || "Untitled volunteer entry"
    case "languages":
      return asText(entry.language) || "Untitled language"
    case "interests":
      return asText(entry.name) || "Untitled interest"
    case "references":
      return asText(entry.name) || "Untitled reference"
    default:
      return asText(entry.title) || "Untitled entry"
  }
}

function resolvePlainHeading(
  content: OriginalContent,
  config: SectionConfiguration,
  sectionId: string,
): string {
  const custom = content.custom_sections.find((section) => section.id === sectionId)
  if (custom) return custom.heading
  const override = config.custom_headings[sectionId]
  if (typeof override === "string" && override.trim() !== "") return override
  if (sectionId in DEFAULT_SECTION_HEADINGS) {
    return DEFAULT_SECTION_HEADINGS[sectionId as keyof typeof DEFAULT_SECTION_HEADINGS]
  }
  return sectionId
}

export function resolveSectionHeading(
  content: OriginalContent,
  config: SectionConfiguration,
  sectionId: string,
): string {
  const combo = config.combined_sections.find((section) => section.id === sectionId)
  if (combo) return combo.heading
  return resolvePlainHeading(content, config, sectionId)
}

function ownerMap(combos: readonly CombinedSection[]): Map<string, string> {
  const owners = new Map<string, string>()
  for (const combo of combos) {
    for (const sectionId of combo.section_ids) {
      if (!owners.has(sectionId)) owners.set(sectionId, combo.id)
    }
  }
  return owners
}

/**
 * Frontend counterpart of the backend section normalizer: keeps section order
 * and combined entry references valid while users edit drafts.
 */
export function normalizeConfiguration(
  content: OriginalContent,
  config: SectionConfiguration,
): SectionConfiguration {
  const known = knownSectionIds(content)

  const keptCombos: CombinedSection[] = []
  const seenComboIds = new Set<string>()
  const owners = new Set<string>()
  for (const combo of config.combined_sections) {
    if (!combo || typeof combo.id !== "string" || seenComboIds.has(combo.id)) continue
    const memberIds: string[] = []
    for (const sectionId of combo.section_ids ?? []) {
      if (
        typeof sectionId !== "string" ||
        memberIds.includes(sectionId) ||
        owners.has(sectionId) ||
        !known.has(sectionId) ||
        !isCombinableSection(content, sectionId)
      ) {
        continue
      }
      memberIds.push(sectionId)
    }
    if (memberIds.length < 2) continue
    const entriesBySection = new Map(
      memberIds.map((sectionId) => [
        sectionId,
        sectionEntries(content, sectionId).map((entry) => entry.id),
      ]),
    )
    const entryOrder: EntryRef[] = []
    const seenRefs = new Set<string>()
    for (const ref of combo.entry_order ?? []) {
      if (!ref || typeof ref.section_id !== "string" || typeof ref.entry_id !== "string") continue
      const entries = entriesBySection.get(ref.section_id)
      if (!entries || !entries.includes(ref.entry_id)) continue
      const key = `${ref.section_id}\u0000${ref.entry_id}`
      if (seenRefs.has(key)) continue
      seenRefs.add(key)
      entryOrder.push({ section_id: ref.section_id, entry_id: ref.entry_id })
    }
    for (const sectionId of memberIds) {
      for (const entryId of entriesBySection.get(sectionId) ?? []) {
        const key = `${sectionId}\u0000${entryId}`
        if (seenRefs.has(key)) continue
        seenRefs.add(key)
        entryOrder.push({ section_id: sectionId, entry_id: entryId })
      }
    }
    seenComboIds.add(combo.id)
    for (const sectionId of memberIds) owners.add(sectionId)
    keptCombos.push({
      id: combo.id,
      heading: typeof combo.heading === "string" ? combo.heading : "",
      section_ids: memberIds,
      entry_order: entryOrder,
    })
  }

  let order: string[] = []
  for (const sectionId of config.section_order ?? []) {
    if (typeof sectionId !== "string" || !known.has(sectionId) || order.includes(sectionId)) continue
    order.push(sectionId)
  }
  if (order.length === 0) order = [...DEFAULT_SECTION_ORDER]
  for (const sectionId of DEFAULT_SECTION_ORDER) {
    if (known.has(sectionId) && !order.includes(sectionId)) order.push(sectionId)
  }
  for (const custom of content.custom_sections) {
    if (!order.includes(custom.id)) order.push(custom.id)
  }

  const customHeadings: Record<string, string> = {}
  for (const [sectionId, heading] of Object.entries(config.custom_headings ?? {})) {
    if (!known.has(sectionId) || typeof heading !== "string") continue
    if (heading.trim() === "") continue
    // Never accept a custom heading for an unknown section; combined ids are not in `known`.
    customHeadings[sectionId] = heading
  }

  const allowedHidden = new Set<string>([...known, ...keptCombos.map((combo) => combo.id)])
  const hidden: string[] = []
  for (const sectionId of config.hidden_sections ?? []) {
    if (typeof sectionId !== "string" || !allowedHidden.has(sectionId) || hidden.includes(sectionId)) {
      continue
    }
    hidden.push(sectionId)
  }

  return {
    section_order: order,
    hidden_sections: hidden,
    custom_headings: customHeadings,
    combined_sections: keptCombos,
  }
}

/** All top-level layout items (hidden ones included) in display order. */
export function layoutItems(content: OriginalContent, config: SectionConfiguration): LayoutItem[] {
  const normalized = normalizeConfiguration(content, config)
  const comboByMember = new Map<string, CombinedSection>()
  for (const combo of normalized.combined_sections) {
    for (const sectionId of combo.section_ids) {
      if (!comboByMember.has(sectionId)) comboByMember.set(sectionId, combo)
    }
  }
  const seenCombos = new Set<string>()
  const items: LayoutItem[] = []
  const pushCombo = (combo: CombinedSection) => {
    items.push({
      kind: "combined",
      id: combo.id,
      heading: combo.heading,
      hidden: normalized.hidden_sections.includes(combo.id),
      isCustom: false,
      combo,
    })
  }
  for (const sectionId of normalized.section_order) {
    const combo = comboByMember.get(sectionId)
    if (combo) {
      if (seenCombos.has(combo.id)) continue
      seenCombos.add(combo.id)
      pushCombo(combo)
      continue
    }
    const custom = content.custom_sections.some((section) => section.id === sectionId)
    items.push({
      kind: "section",
      id: sectionId,
      heading: resolvePlainHeading(content, normalized, sectionId),
      hidden: normalized.hidden_sections.includes(sectionId),
      isCustom: custom,
      entryCount: sectionEntryCount(content, sectionId),
      combinable: isCombinableSection(content, sectionId),
    })
  }
  for (const combo of normalized.combined_sections) {
    if (!seenCombos.has(combo.id)) pushCombo(combo)
  }
  return items
}

export function visibleLayoutItems(
  content: OriginalContent,
  config: SectionConfiguration,
): LayoutItem[] {
  return layoutItems(content, config).filter((item) => !item.hidden)
}

export function combinableCandidates(
  content: OriginalContent,
  config: SectionConfiguration,
): CombinableCandidate[] {
  const normalized = normalizeConfiguration(content, config)
  const owners = ownerMap(normalized.combined_sections)
  const candidates: CombinableCandidate[] = []
  for (const sectionId of normalized.section_order) {
    if (!isCombinableSection(content, sectionId) || owners.has(sectionId)) continue
    candidates.push({
      id: sectionId,
      heading: resolvePlainHeading(content, normalized, sectionId),
      entryCount: sectionEntryCount(content, sectionId),
    })
  }
  return candidates
}

export function suggestedCombinedHeading(headings: readonly string[]): string {
  const cleaned = headings.map((heading) => heading.trim()).filter(Boolean)
  return cleaned.join(" & ").slice(0, 100)
}

export function combineSections(
  content: OriginalContent,
  config: SectionConfiguration,
  sectionIds: readonly string[],
  heading: string,
): SectionOperationResult {
  const normalized = normalizeConfiguration(content, config)
  const trimmedHeading = heading.trim()
  if (!trimmedHeading) {
    return { ok: false, error: "Enter a heading for the combined section." }
  }
  if (trimmedHeading.length > 100) {
    return { ok: false, error: "Headings must be 100 characters or fewer." }
  }
  const members: string[] = []
  for (const sectionId of sectionIds) {
    if (!members.includes(sectionId)) members.push(sectionId)
  }
  if (members.length < 2) {
    return { ok: false, error: "Choose at least two sections to combine." }
  }
  if (normalized.combined_sections.length >= 20) {
    return { ok: false, error: "You can combine up to 20 sections." }
  }
  const totalEntries = members.reduce(
    (total, sectionId) => total + sectionEntries(content, sectionId).length,
    0,
  )
  if (totalEntries > 500) {
    return { ok: false, error: "A combined section can include up to 500 entries." }
  }
  const owners = ownerMap(normalized.combined_sections)
  for (const sectionId of members) {
    if (!knownSectionIds(content).has(sectionId) || !isCombinableSection(content, sectionId)) {
      return { ok: false, error: "Only sections with entry lists can be combined." }
    }
    if (owners.has(sectionId)) {
      return { ok: false, error: "A section can only belong to one combined section at a time." }
    }
  }
  const comboId = newCombinedSectionId(normalized.combined_sections.map((combo) => combo.id))
  const entryOrder: EntryRef[] = []
  for (const sectionId of members) {
    for (const entry of sectionEntries(content, sectionId)) {
      entryOrder.push({ section_id: sectionId, entry_id: entry.id })
    }
  }
  const combined: CombinedSection = {
    id: comboId,
    heading: trimmedHeading,
    section_ids: members,
    entry_order: entryOrder,
  }
  return {
    ok: true,
    content,
    configuration: normalizeConfiguration(content, {
      ...normalized,
      hidden_sections: normalized.hidden_sections.filter((id) => !members.includes(id)),
      combined_sections: [...normalized.combined_sections, combined],
    }),
  }
}

export function splitCombinedSection(
  content: OriginalContent,
  config: SectionConfiguration,
  comboId: string,
): SectionConfiguration {
  const normalized = normalizeConfiguration(content, config)
  if (!normalized.combined_sections.some((combo) => combo.id === comboId)) return normalized
  return normalizeConfiguration(content, {
    ...normalized,
    combined_sections: normalized.combined_sections.filter((combo) => combo.id !== comboId),
    hidden_sections: normalized.hidden_sections.filter((id) => id !== comboId),
  })
}

export function toggleSectionHidden(
  content: OriginalContent,
  config: SectionConfiguration,
  itemId: string,
): SectionConfiguration {
  const normalized = normalizeConfiguration(content, config)
  const isKnown = knownSectionIds(content).has(itemId)
  const isCombo = normalized.combined_sections.some((combo) => combo.id === itemId)
  const isComboMember = normalized.combined_sections.some((combo) =>
    combo.section_ids.includes(itemId),
  )
  if ((!isKnown && !isCombo) || isComboMember) return normalized
  const hidden = normalized.hidden_sections.includes(itemId)
    ? normalized.hidden_sections.filter((id) => id !== itemId)
    : [...normalized.hidden_sections, itemId]
  return normalizeConfiguration(content, { ...normalized, hidden_sections: hidden })
}

export function renameSection(
  content: OriginalContent,
  config: SectionConfiguration,
  sectionId: string,
  rawHeading: string,
): { content: OriginalContent; configuration: SectionConfiguration } {
  const normalized = normalizeConfiguration(content, config)
  if (normalized.combined_sections.some((combo) => combo.id === sectionId)) {
    return {
      content,
      configuration: normalizeConfiguration(content, {
        ...normalized,
        combined_sections: normalized.combined_sections.map((combo) =>
          combo.id === sectionId ? { ...combo, heading: rawHeading } : combo,
        ),
      }),
    }
  }
  if (content.custom_sections.some((section) => section.id === sectionId)) {
    const nextContent: OriginalContent = {
      ...content,
      custom_sections: content.custom_sections.map((section) =>
        section.id === sectionId ? { ...section, heading: rawHeading } : section,
      ),
    }
    return {
      content: nextContent,
      configuration: normalizeConfiguration(nextContent, normalized),
    }
  }
  if (knownSectionIds(content).has(sectionId)) {
    const customHeadings = { ...normalized.custom_headings }
    if (rawHeading.trim() === "") {
      delete customHeadings[sectionId]
    } else {
      customHeadings[sectionId] = rawHeading
    }
    return {
      content,
      configuration: normalizeConfiguration(content, {
        ...normalized,
        custom_headings: customHeadings,
      }),
    }
  }
  return { content, configuration: normalized }
}

/** Moves one visible layout item past its nearest visible neighbour. */
export function moveLayoutSection(
  content: OriginalContent,
  config: SectionConfiguration,
  itemId: string,
  direction: "up" | "down",
): SectionConfiguration {
  const normalized = normalizeConfiguration(content, config)
  const comboByMember = new Map<string, string>()
  for (const combo of normalized.combined_sections) {
    for (const sectionId of combo.section_ids) comboByMember.set(sectionId, combo.id)
  }
  type Unit = { key: string; ids: string[]; hidden: boolean }
  const units: Unit[] = []
  const seenCombos = new Set<string>()
  for (const sectionId of normalized.section_order) {
    const comboId = comboByMember.get(sectionId)
    if (comboId) {
      if (seenCombos.has(comboId)) continue
      seenCombos.add(comboId)
      const combo = normalized.combined_sections.find((item) => item.id === comboId)
      if (!combo) continue
      const memberIds = normalized.section_order.filter((id) => combo.section_ids.includes(id))
      units.push({
        key: comboId,
        ids: memberIds.length > 0 ? memberIds : [...combo.section_ids],
        hidden: normalized.hidden_sections.includes(comboId),
      })
      continue
    }
    units.push({
      key: sectionId,
      ids: [sectionId],
      hidden: normalized.hidden_sections.includes(sectionId),
    })
  }
  const index = units.findIndex((unit) => unit.key === itemId)
  if (index < 0) return normalized
  const step = direction === "up" ? -1 : 1
  let neighbour = index + step
  while (neighbour >= 0 && neighbour < units.length && units[neighbour].hidden) {
    neighbour += step
  }
  if (neighbour < 0 || neighbour >= units.length) return normalized
  const nextUnits = [...units]
  const currentUnit = nextUnits[index]
  nextUnits[index] = nextUnits[neighbour]
  nextUnits[neighbour] = currentUnit
  return normalizeConfiguration(content, {
    ...normalized,
    section_order: nextUnits.flatMap((unit) => unit.ids),
  })
}

export function moveCombinedEntry(
  content: OriginalContent,
  config: SectionConfiguration,
  comboId: string,
  index: number,
  direction: "up" | "down",
): SectionConfiguration {
  const normalized = normalizeConfiguration(content, config)
  const combo = normalized.combined_sections.find((item) => item.id === comboId)
  if (!combo) return normalized
  const target = index + (direction === "up" ? -1 : 1)
  if (index < 0 || index >= combo.entry_order.length || target < 0 || target >= combo.entry_order.length) {
    return normalized
  }
  const entryOrder = [...combo.entry_order]
  const current = entryOrder[index]
  entryOrder[index] = entryOrder[target]
  entryOrder[target] = current
  return normalizeConfiguration(content, {
    ...normalized,
    combined_sections: normalized.combined_sections.map((item) =>
      item.id === comboId ? { ...item, entry_order: entryOrder } : item,
    ),
  })
}

export function addCustomSection(
  content: OriginalContent,
  config: SectionConfiguration,
  heading = "Custom section",
): { content: OriginalContent; configuration: SectionConfiguration; sectionId: string } {
  const normalized = normalizeConfiguration(content, config)
  const sectionId = newCustomSectionId(content.custom_sections.map((section) => section.id))
  const section: CustomSection = {
    id: sectionId,
    heading: heading.trim() || "Custom section",
    description: "",
    entries: [],
  }
  const nextContent: OriginalContent = {
    ...content,
    custom_sections: [...content.custom_sections, section],
  }
  return {
    content: nextContent,
    configuration: normalizeConfiguration(nextContent, {
      ...normalized,
      section_order: [...normalized.section_order, sectionId],
    }),
    sectionId,
  }
}

export function removeCustomSection(
  content: OriginalContent,
  config: SectionConfiguration,
  sectionId: string,
): { content: OriginalContent; configuration: SectionConfiguration } {
  const normalized = normalizeConfiguration(content, config)
  if (!content.custom_sections.some((section) => section.id === sectionId)) {
    return { content, configuration: normalized }
  }
  const nextContent: OriginalContent = {
    ...content,
    custom_sections: content.custom_sections.filter((section) => section.id !== sectionId),
  }
  const droppedCombos = new Set(
    normalized.combined_sections
      .filter(
        (combo) =>
          combo.section_ids.includes(sectionId) &&
          combo.section_ids.filter((id) => id !== sectionId).length < 2,
      )
      .map((combo) => combo.id),
  )
  const nextConfig = normalizeConfiguration(nextContent, {
    ...normalized,
    section_order: normalized.section_order.filter((id) => id !== sectionId),
    hidden_sections: normalized.hidden_sections.filter(
      (id) => id !== sectionId && !droppedCombos.has(id),
    ),
    custom_headings: Object.fromEntries(
      Object.entries(normalized.custom_headings).filter(([key]) => key !== sectionId),
    ),
    combined_sections: normalized.combined_sections.map((combo) =>
      combo.section_ids.includes(sectionId)
        ? {
            ...combo,
            section_ids: combo.section_ids.filter((id) => id !== sectionId),
            entry_order: combo.entry_order.filter((ref) => ref.section_id !== sectionId),
          }
        : combo,
    ),
  })
  return { content: nextContent, configuration: nextConfig }
}
