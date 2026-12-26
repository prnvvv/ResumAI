import { describe, expect, it } from "vitest"
import {
  createDefaultSectionConfiguration,
  createEducationEntry,
  createEmptyOriginalContent,
  createExperienceEntry,
  createProjectEntry,
} from "@/lib/builder/constants"
import {
  addCustomSection,
  combineSections,
  combinableCandidates,
  entryDisplayLabel,
  layoutItems,
  moveCombinedEntry,
  moveLayoutSection,
  normalizeConfiguration,
  removeCustomSection,
  renameSection,
  splitCombinedSection,
  suggestedCombinedHeading,
  toggleSectionHidden,
  visibleLayoutItems,
} from "@/lib/builder/sections"
import type { OriginalContent } from "@/lib/builder/types"

function contentWithSamples(): OriginalContent {
  const content = createEmptyOriginalContent()
  content.education = [
    { ...createEducationEntry(), id: "edu-1", institution: "MIT", degree: "BSc" },
    { ...createEducationEntry(), id: "edu-2", institution: "ETH", degree: "MSc" },
  ]
  content.experience = [
    { ...createExperienceEntry(), id: "exp-1", company: "Acme", job_title: "Engineer" },
  ]
  content.projects = [
    { ...createProjectEntry(), id: "prj-1", name: "ResumAI" },
  ]
  return content
}

describe("normalizeConfiguration", () => {
  it("sanitises order, hidden sections and custom headings", () => {
    const content = contentWithSamples()
    const normalized = normalizeConfiguration(content, {
      section_order: ["education", "unknown", "education", "combo_1", "experience"],
      hidden_sections: ["education", "unknown", "combo_1", "education"],
      custom_headings: { education: "Academics", unknown: "Nope", experience: "   " },
      combined_sections: [],
    })
    expect(normalized.section_order.slice(0, 3)).toEqual(["education", "experience", "personal_info"])
    expect(normalized.section_order).not.toContain("unknown")
    expect(normalized.section_order).not.toContain("combo_1")
    expect(normalized.section_order).toContain("interests")
    expect(normalized.hidden_sections).toEqual(["education"])
    expect(normalized.custom_headings).toEqual({ education: "Academics" })
  })

  it("fills defaults for empty section order", () => {
    const normalized = normalizeConfiguration(contentWithSamples(), {
      section_order: [],
      hidden_sections: [],
      custom_headings: {},
      combined_sections: [],
    })
    expect(normalized.section_order[0]).toBe("personal_info")
    expect(normalized.section_order).toContain("education")
    expect(new Set(normalized.section_order).size).toBe(normalized.section_order.length)
  })

  it("keeps valid combined sections, repairs entry order and rejects invalid members", () => {
    const content = contentWithSamples()
    const normalized = normalizeConfiguration(content, {
      ...createDefaultSectionConfiguration(),
      hidden_sections: ["combo_keep", "combo_drop", "combo_bad"],
      combined_sections: [
        {
          id: "combo_keep",
          heading: "Experience & Projects",
          section_ids: ["experience", "projects", "personal_info", "experience"],
          entry_order: [
            { section_id: "projects", entry_id: "prj-1" },
            { section_id: "projects", entry_id: "prj-1" },
            { section_id: "projects", entry_id: "missing" },
          ],
        },
        {
          id: "combo_drop",
          heading: "Too small",
          section_ids: ["education"],
          entry_order: [],
        },
        {
          id: "combo_bad",
          heading: "Bad members",
          section_ids: ["skills", "summary"],
          entry_order: [],
        },
      ],
    })
    expect(normalized.combined_sections).toHaveLength(1)
    const combo = normalized.combined_sections[0]
    expect(combo.id).toBe("combo_keep")
    expect(combo.section_ids).toEqual(["experience", "projects"])
    expect(combo.entry_order).toEqual([
      { section_id: "projects", entry_id: "prj-1" },
      { section_id: "experience", entry_id: "exp-1" },
    ])
    expect(normalized.hidden_sections).toEqual(["combo_keep"])
  })

  it("appends new entries to the end of an existing combined section order", () => {
    const content = contentWithSamples()
    const before = normalizeConfiguration(content, {
      ...createDefaultSectionConfiguration(),
      combined_sections: [
        {
          id: "combo_1",
          heading: "Education & Experience",
          section_ids: ["education", "experience"],
          entry_order: [
            { section_id: "education", entry_id: "edu-1" },
            { section_id: "experience", entry_id: "exp-1" },
          ],
        },
      ],
    })
    const grown: OriginalContent = {
      ...content,
      education: [...content.education, { ...createEducationEntry(), id: "edu-3" }],
    }
    const after = normalizeConfiguration(grown, before)
    expect(after.combined_sections[0].entry_order.map((ref) => ref.entry_id)).toEqual([
      "edu-1",
      "exp-1",
      "edu-2",
      "edu-3",
    ])
  })
})

describe("layoutItems", () => {
  it("places each combined section once at its first member position", () => {
    const content = contentWithSamples()
    const withCombo = normalizeConfiguration(content, {
      ...createDefaultSectionConfiguration(),
      section_order: [
        "personal_info",
        "education",
        "summary",
        "experience",
        "projects",
      ],
      combined_sections: [
        {
          id: "combo_1",
          heading: "Education & Experience",
          section_ids: ["education", "experience"],
          entry_order: [],
        },
      ],
    })
    const items = layoutItems(content, withCombo)
    expect(items.map((item) => item.id).slice(0, 4)).toEqual([
      "personal_info",
      "combo_1",
      "summary",
      "projects",
    ])
    const combo = items.find((item) => item.id === "combo_1")
    expect(combo).toMatchObject({
      kind: "combined",
      heading: "Education & Experience",
      hidden: false,
    })
    expect(items.some((item) => item.id === "experience")).toBe(false)
    expect(items.some((item) => item.id === "education")).toBe(false)
  })

  it("hides combined sections through the combined id and filters visible items", () => {
    const content = contentWithSamples()
    const withCombo = normalizeConfiguration(content, {
      ...createDefaultSectionConfiguration(),
      hidden_sections: ["combo_1"],
      combined_sections: [
        {
          id: "combo_1",
          heading: "Education & Experience",
          section_ids: ["education", "experience"],
          entry_order: [],
        },
      ],
    })
    const items = layoutItems(content, withCombo)
    const combo = items.find((item) => item.id === "combo_1")
    expect(combo?.hidden).toBe(true)
    const visible = visibleLayoutItems(content, withCombo)
    expect(visible.some((item) => item.id === "combo_1")).toBe(false)
    expect(visible.some((item) => item.id === "education")).toBe(false)
  })

  it("resolves default, renamed, custom and combined headings", () => {
    const content = contentWithSamples()
    content.custom_sections = [{ id: "custom_1", heading: "Patents", description: "", entries: [] }]
    const configWithNames = normalizeConfiguration(content, {
      ...createDefaultSectionConfiguration(),
      section_order: [...createDefaultSectionConfiguration().section_order, "custom_1"],
      custom_headings: { education: "Academics" },
      combined_sections: [
        {
          id: "combo_1",
          heading: "Experience & Projects",
          section_ids: ["experience", "projects"],
          entry_order: [],
        },
      ],
    })
    const items = layoutItems(content, configWithNames)
    expect(items.find((item) => item.id === "education")?.heading).toBe("Academics")
    expect(items.find((item) => item.id === "skills")?.heading).toBe("Skills")
    expect(items.find((item) => item.id === "custom_1")?.heading).toBe("Patents")
    expect(items.find((item) => item.id === "combo_1")?.heading).toBe("Experience & Projects")
  })
})

describe("combineSections and splitCombinedSection", () => {
  it("combines entry sections, records all entries and unhides members", () => {
    const content = contentWithSamples()
    const result = combineSections(content, {
      ...createDefaultSectionConfiguration(),
      hidden_sections: ["education", "projects"],
      section_order: [
        "personal_info",
        "projects",
        "summary",
        "education",
        "experience",
        ...createDefaultSectionConfiguration().section_order.slice(7),
      ],
    }, ["education", "projects"], "  Education & Projects  ")
    expect(result.ok).toBe(true)
    if (!result.ok) return
    expect(result.configuration.combined_sections).toHaveLength(1)
    const combo = result.configuration.combined_sections[0]
    expect(combo.id).toMatch(/^combo_/)
    expect(combo.heading).toBe("Education & Projects")
    expect(combo.section_ids).toEqual(["education", "projects"])
    expect(combo.entry_order.map((ref) => `${ref.section_id}:${ref.entry_id}`)).toEqual([
      "education:edu-1",
      "education:edu-2",
      "projects:prj-1",
    ])
    expect(result.configuration.hidden_sections).toEqual([])
    expect(result.configuration.section_order).not.toContain(combo.id)
    expect(result.content.education).toHaveLength(2)
    expect(result.content.projects).toHaveLength(1)
  })

  it("rejects invalid combine requests", () => {
    const content = contentWithSamples()
    const base = createDefaultSectionConfiguration()
    expect(combineSections(content, base, ["education"], "Heading")).toMatchObject({ ok: false })
    expect(combineSections(content, base, ["education", "projects"], "   ")).toMatchObject({
      ok: false,
    })
    expect(
      combineSections(content, base, ["education", "projects"], "x".repeat(101)),
    ).toMatchObject({ ok: false })
    expect(combineSections(content, base, ["education", "summary"], "Heading")).toMatchObject({
      ok: false,
    })
    expect(combineSections(content, base, ["education", "unknown"], "Heading")).toMatchObject({
      ok: false,
    })
  })

  it("prevents combining a section twice and enforces limits", () => {
    const content = contentWithSamples()
    const first = combineSections(
      content,
      createDefaultSectionConfiguration(),
      ["education", "projects"],
      "First",
    )
    expect(first.ok).toBe(true)
    if (!first.ok) return
    const second = combineSections(first.content, first.configuration, ["projects", "experience"], "Second")
    expect(second).toMatchObject({ ok: false, error: "A section can only belong to one combined section at a time." })

    const crowded = createEmptyOriginalContent()
    crowded.education = Array.from({ length: 501 }, (_, index) => ({
      ...createEducationEntry(),
      id: `edu-${index}`,
    }))
    expect(
      combineSections(crowded, createDefaultSectionConfiguration(), ["education", "experience"], "Too big"),
    ).toMatchObject({ ok: false, error: "A combined section can include up to 500 entries." })
  })

  it("splits a combined section without deleting data and clears its hidden flag", () => {
    const content = contentWithSamples()
    const combined = combineSections(
      content,
      createDefaultSectionConfiguration(),
      ["education", "projects"],
      "Combined",
    )
    if (!combined.ok) throw new Error("combine failed")
    const comboId = combined.configuration.combined_sections[0].id
    const withHidden = toggleSectionHidden(content, combined.configuration, comboId)
    expect(withHidden.hidden_sections).toContain(comboId)
    const split = splitCombinedSection(content, withHidden, comboId)
    expect(split.combined_sections).toEqual([])
    expect(split.hidden_sections).not.toContain(comboId)
    const ids = layoutItems(content, split).map((item) => item.id)
    expect(ids).toContain("education")
    expect(ids).toContain("projects")
    expect(content.education).toHaveLength(2)
    expect(content.projects).toHaveLength(1)
  })

  it("suggests a combined heading from member headings", () => {
    expect(suggestedCombinedHeading(["Education", " Projects ", ""])).toBe("Education & Projects")
    expect(suggestedCombinedHeading(["x".repeat(60), "y".repeat(60)])).toHaveLength(100)
  })
})

describe("layout mutations", () => {
  it("hides sections and combined items but rejects hidden combo members", () => {
    const content = contentWithSamples()
    const combined = combineSections(
      content,
      createDefaultSectionConfiguration(),
      ["education", "projects"],
      "Combined",
    )
    if (!combined.ok) throw new Error("combine failed")
    const comboId = combined.configuration.combined_sections[0].id
    const hiddenMember = toggleSectionHidden(
      combined.content,
      combined.configuration,
      "education",
    )
    expect(hiddenMember.hidden_sections).not.toContain("education")
    const hiddenCombo = toggleSectionHidden(combined.content, combined.configuration, comboId)
    expect(hiddenCombo.hidden_sections).toContain(comboId)
    const unhidden = toggleSectionHidden(combined.content, hiddenCombo, comboId)
    expect(unhidden.hidden_sections).not.toContain(comboId)
    const hiddenPlain = toggleSectionHidden(content, createDefaultSectionConfiguration(), "education")
    expect(hiddenPlain.hidden_sections).toEqual(["education"])
  })

  it("renames built-in, custom and combined section headings", () => {
    const content = contentWithSamples()
    const renamedBuiltIn = renameSection(content, createDefaultSectionConfiguration(), "education", "Academics")
    expect(renamedBuiltIn.configuration.custom_headings.education).toBe("Academics")
    const cleared = renameSection(content, renamedBuiltIn.configuration, "education", "  ")
    expect(cleared.configuration.custom_headings.education).toBeUndefined()

    const added = addCustomSection(content, createDefaultSectionConfiguration())
    const renamedCustom = renameSection(added.content, added.configuration, added.sectionId, "Volunteering")
    expect(
      renamedCustom.content.custom_sections.find((section) => section.id === added.sectionId)?.heading,
    ).toBe("Volunteering")

    const combined = combineSections(content, createDefaultSectionConfiguration(), ["education", "projects"], "Old")
    if (!combined.ok) throw new Error("combine failed")
    const comboId = combined.configuration.combined_sections[0].id
    const renamedCombo = renameSection(combined.content, combined.configuration, comboId, "New")
    expect(renamedCombo.configuration.combined_sections[0].heading).toBe("New")
  })

  it("moves layout items while skipping hidden neighbours and keeping combined units together", () => {
    const content = contentWithSamples()
    const combined = combineSections(
      content,
      {
        ...createDefaultSectionConfiguration(),
        section_order: ["personal_info", "summary", "education", "projects"],
        hidden_sections: ["summary"],
      },
      ["education", "projects"],
      "Combined",
    )
    if (!combined.ok) throw new Error("combine failed")
    const comboId = combined.configuration.combined_sections[0].id
    const movedUp = moveLayoutSection(combined.content, combined.configuration, comboId, "up")
    const orderAfterUp = visibleLayoutItems(combined.content, movedUp).map((item) => item.id)
    expect(orderAfterUp.slice(0, 2)).toEqual([comboId, "personal_info"])
    expect(movedUp.section_order.indexOf("education")).toBeLessThan(movedUp.section_order.indexOf("projects"))
    const comboItems = layoutItems(combined.content, movedUp).filter((item) => item.id === comboId)
    expect(comboItems).toHaveLength(1)
    const movedAgain = moveLayoutSection(combined.content, movedUp, comboId, "up")
    expect(movedAgain.section_order).toEqual(movedUp.section_order)
  })

  it("reorders entries inside a combined section only", () => {
    const content = contentWithSamples()
    const combined = combineSections(
      content,
      createDefaultSectionConfiguration(),
      ["education", "projects"],
      "Combined",
    )
    if (!combined.ok) throw new Error("combine failed")
    const comboId = combined.configuration.combined_sections[0].id
    const moved = moveCombinedEntry(combined.content, combined.configuration, comboId, 2, "up")
    expect(moved.combined_sections[0].entry_order.map((ref) => ref.entry_id)).toEqual([
      "edu-1",
      "prj-1",
      "edu-2",
    ])
    const unchanged = moveCombinedEntry(combined.content, combined.configuration, comboId, 0, "up")
    expect(unchanged.combined_sections[0].entry_order.map((ref) => ref.entry_id)).toEqual([
      "edu-1",
      "edu-2",
      "prj-1",
    ])
  })

  it("lists only uncombined combinable sections as candidates", () => {
    const content = contentWithSamples()
    const baseCandidates = combinableCandidates(content, createDefaultSectionConfiguration()).map(
      (candidate) => candidate.id,
    )
    expect(baseCandidates).toContain("education")
    expect(baseCandidates).toContain("projects")
    expect(baseCandidates).not.toContain("personal_info")
    expect(baseCandidates).not.toContain("summary")
    expect(baseCandidates).not.toContain("skills")
    const combined = combineSections(content, createDefaultSectionConfiguration(), ["education", "projects"], "C")
    if (!combined.ok) throw new Error("combine failed")
    const after = combinableCandidates(combined.content, combined.configuration).map((candidate) => candidate.id)
    expect(after).not.toContain("education")
    expect(after).not.toContain("projects")
  })

  it("adds and removes custom sections, dropping invalid combined sections", () => {
    const content = contentWithSamples()
    const added = addCustomSection(content, createDefaultSectionConfiguration())
    expect(added.configuration.section_order).toContain(added.sectionId)
    const combined = combineSections(added.content, added.configuration, [added.sectionId, "projects"], "Custom Projects")
    if (!combined.ok) throw new Error("combine failed")
    const removed = removeCustomSection(combined.content, combined.configuration, added.sectionId)
    expect(removed.content.custom_sections).toHaveLength(0)
    expect(removed.configuration.combined_sections).toHaveLength(0)
    expect(removed.configuration.hidden_sections).not.toContain(added.sectionId)
    expect(removed.configuration.section_order).not.toContain(added.sectionId)
  })

  it("computes readable entry labels for combined entry reordering", () => {
    const content = contentWithSamples()
    expect(entryDisplayLabel(content, "education", "edu-1")).toBe("MIT")
    expect(entryDisplayLabel(content, "experience", "exp-1")).toBe("Engineer · Acme")
    expect(entryDisplayLabel(content, "projects", "prj-1")).toBe("ResumAI")
    expect(entryDisplayLabel(content, "projects", "missing")).toBe("Untitled entry")
  })
})
