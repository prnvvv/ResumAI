import { describe, expect, it } from "vitest"
import {
  ALL_MASCOT_FILES,
  FOOTER_MASCOT_FILES,
  FOOTER_MASCOTS,
  HERO_MASCOT_FILES,
  HERO_MASCOTS,
} from "../mascots"

describe("mascot asset mapping", () => {
  it("lists all 24 local mascot files", () => {
    expect(ALL_MASCOT_FILES).toHaveLength(24)
  })

  it("maps the six hero slots to the preferred files, each with a loaded src", () => {
    expect(HERO_MASCOT_FILES).toEqual({
      topR: "neck_tie.png",
      besideS: "paper_clip.png",
      onAI: "pink_pages.png",
      gerald: "coffee_mug.png",
      inU: "idea_bulb.png",
      inMV: "brain.png",
    })
    for (const slot of Object.keys(HERO_MASCOTS) as (keyof typeof HERO_MASCOTS)[]) {
      const mascot = HERO_MASCOTS[slot]
      expect(mascot.file).toBe(HERO_MASCOT_FILES[slot])
      expect(ALL_MASCOT_FILES).toContain(mascot.file)
      expect(mascot.src).toBeTruthy()
    }
  })

  it("maps the six footer slots to cutout mascots, each with a loaded src", () => {
    expect(FOOTER_MASCOT_FILES).toEqual({
      peekFiles: "files.png",
      peekPen: "pen.png",
      peekLens: "lens.png",
      letter: "offer_letter.png",
      star: "shining_star.png",
      suitcase: "suitcase.png",
    })
    for (const slot of Object.keys(FOOTER_MASCOTS) as (keyof typeof FOOTER_MASCOTS)[]) {
      const mascot = FOOTER_MASCOTS[slot]
      expect(mascot.file).toBe(FOOTER_MASCOT_FILES[slot])
      expect(ALL_MASCOT_FILES).toContain(mascot.file)
      expect(mascot.src).toBeTruthy()
      expect(mascot.file.endsWith(".png")).toBe(true)
    }
  })

  it("keeps hero and footer mascots distinct", () => {
    const heroFiles = Object.values(HERO_MASCOT_FILES)
    const footerFiles = Object.values(FOOTER_MASCOT_FILES)
    expect(new Set([...heroFiles, ...footerFiles]).size).toBe(12)
    for (const file of heroFiles) expect(footerFiles).not.toContain(file)
  })
})
