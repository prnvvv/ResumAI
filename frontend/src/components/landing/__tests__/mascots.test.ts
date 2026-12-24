import { describe, expect, it } from "vitest"
import {
  ALL_MASCOT_FILES,
  HERO_MASCOT_FILES,
  HERO_MASCOTS,
  MARQUEE_FILES,
  MARQUEE_MASCOTS,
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

  it("puts the other 18 files in the marquee", () => {
    expect(MARQUEE_FILES).toHaveLength(18)
    expect(MARQUEE_MASCOTS.map((m) => m.name)).toEqual([...MARQUEE_FILES])
    for (const mascot of MARQUEE_MASCOTS) expect(mascot.src).toBeTruthy()
  })

  it("uses every local file exactly once across hero and marquee", () => {
    const heroFiles = Object.values(HERO_MASCOT_FILES)
    const marqueeFiles = MARQUEE_MASCOTS.map((m) => m.name)
    const combined = [...heroFiles, ...marqueeFiles]
    expect(combined).toHaveLength(24)
    expect(new Set(combined).size).toBe(24)
    expect([...combined].sort()).toEqual([...ALL_MASCOT_FILES].sort())
    for (const file of heroFiles) expect(marqueeFiles).not.toContain(file)
  })
})
