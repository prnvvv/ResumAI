import { describe, expect, it } from "vitest"
import {
  CENTRES,
  DESIGN_W,
  FAR,
  HERO_H,
  LET_GO,
  LOOK,
  MAX,
  NEAR,
  SPIN,
  STAGE_H,
  TAU_LETTER,
  TAU_LOOK,
  THEMES,
  WORD,
  approach,
  clamp01,
  computeScale,
  extrusionFor,
  glyphs,
  letsGo,
  lookAt,
  nextTheme,
  pendulum,
  pullAt,
  round1,
  stretchTargets,
} from "../resumai-motion"

describe("resumai motion constants", () => {
  it("uses the ResumAI design constants", () => {
    expect(WORD).toEqual(["R", "E", "S", "U", "M", "A", "I"])
    expect(CENTRES).toEqual([106, 284, 482, 672, 888, 1104, 1259])
    expect(DESIGN_W).toBe(1344)
    expect(STAGE_H).toBe(756)
    expect(HERO_H).toBe(668)
    expect(MAX).toBe(70)
    expect(NEAR).toBe(0.139)
    expect(FAR).toBe(0.462)
    expect(TAU_LETTER).toBe(105)
    expect(LOOK).toBe(175)
    expect(TAU_LOOK).toBe(300)
    expect(SPIN).toBe(6)
    expect(LET_GO).toBe(5)
  })
})

describe("helpers", () => {
  it("clamps, approaches and rounds", () => {
    expect(clamp01(-2)).toBe(0)
    expect(clamp01(0.4)).toBe(0.4)
    expect(clamp01(4)).toBe(1)
    expect(approach(0, 10, 0, 100)).toBe(0)
    expect(approach(0, 100, 100, 105)).toBeCloseTo(100 * (1 - Math.exp(-100 / 105)), 8)
    expect(round1(12.345)).toBe(12.3)
    expect(round1(-0.04)).toBe(-0)
  })
})

describe("wordmark glyphs", () => {
  it("exactly preserves the tested paths", () => {
    expect(glyphs).toHaveLength(7)
    expect(glyphs[0](0)).toBe(
      "M17 184H125C172 184 196 217 196 265C196 305 180 332 152 345L200 440L147 465L92 355H80V450H17Z M80 245V297H118C141 297 141 245 118 245Z",
    )
    expect(glyphs[1](10)).toBe("M213 183H355V243H275V281H343V342H275V470H355V535H213Z")
    expect(glyphs[2](0)).toBe(
      "M540 183V244H470C452 244 452 272 470 275C530 285 570 320 570 380V540C570 595 535 625 480 625H425V560H490C502 560 508 552 508 540V385C508 368 500 362 480 358C420 350 394 320 394 265C394 215 425 183 475 183Z",
    )
    expect(glyphs[3](12)).toBe(
      "M578 183H641V602C641 644 703 644 703 602V183H766V602C766 657 730 692 672 692C614 692 578 657 578 602Z",
    )
    expect(glyphs[4](0)).toBe(
      "M774 183H837V205L888 274L940 205V183H1003V680H940V300L888 375L837 300V680H774Z",
    )
    expect(glyphs[5](7)).toBe(
      "M1010 602V275C1010 220 1050 183 1104 183C1158 183 1198 220 1198 275V602H1135V369H1073V602Z M1073 306H1135V275C1135 235 1073 235 1073 275Z",
    )
    expect(glyphs[6](12)).toBe("M1228 183H1290V520H1228Z")
  })

  it("lengthens with e", () => {
    for (const glyph of glyphs) {
      expect(glyph(40)).not.toBe(glyph(0))
    }
  })
})

describe("stretch targets", () => {
  it("is zero without a pointer", () => {
    const out = [1, 2, 3, 4, 5, 6, 7]
    expect(stretchTargets(null, out)).toEqual([0, 0, 0, 0, 0, 0, 0])
  })

  it("pulls hardest under a letter centre and eases to rest by FAR", () => {
    expect(pullAt(0, DESIGN_W)).toBe(1)
    expect(pullAt(NEAR * DESIGN_W, DESIGN_W)).toBeCloseTo(1, 8)
    expect(pullAt(FAR * DESIGN_W, DESIGN_W)).toBe(0)
    expect(pullAt(-FAR * DESIGN_W, DESIGN_W)).toBe(0)

    const out = Array(7).fill(0) as number[]
    stretchTargets(482, out)
    expect(out[2]).toBe(MAX)
    expect(out.every((v) => v >= 0 && v <= MAX)).toBe(true)
    expect(out.filter((v) => v > 0).length).toBeLessThan(7)

    let sum = 0
    stretchTargets(100, out)
    for (const v of out) sum += v
    expect(sum).toBeGreaterThan(0)
  })
})

describe("card look and Gerald's pendulum", () => {
  it("maps pointer position to a clamped look angle", () => {
    expect(lookAt(0, 0)).toEqual({ rx: -0, ry: 0 })
    expect(lookAt(1, 1)).toEqual({ rx: -LOOK, ry: LOOK })
    expect(lookAt(-1, -1)).toEqual({ rx: LOOK, ry: -LOOK })
    expect(lookAt(4, -9)).toEqual({ rx: LOOK, ry: LOOK })
  })

  it("dots and pokes", () => {
    expect(letsGo(0)).toBe(false)
    expect(letsGo(4)).toBe(false)
    expect(letsGo(5)).toBe(true)
    expect(letsGo(10)).toBe(true)
    expect(letsGo(6)).toBe(false)
  })

  it("swings toward rest", () => {
    let a = 0.12
    let w = 0
    for (let i = 0; i < 600; i++) {
      const q = pendulum(a, w, 16)
      a = q[0]
      w = q[1]
    }
    expect(Math.abs(a)).toBeLessThan(0.01)
    expect(Math.abs(w)).toBeLessThan(0.01)
  })

  it("clamps a huge frame delta like Bunkum", () => {
    const [a, w] = pendulum(0.4, 0, 100000)
    expect(Number.isFinite(a)).toBe(true)
    expect(Number.isFinite(w)).toBe(true)
  })
})

describe("themes", () => {
  it("has the four ResumAI themes", () => {
    expect(THEMES).toEqual([
      { name: "Cobalt", bg: "#2251d6", fg: "#fde48a", deep: "#14224d" },
      { name: "Tomato", bg: "#ff4a2e", fg: "#6e0d05", deep: "#3d0702" },
      { name: "Night", bg: "#0c0c10", fg: "#f6f1e3", deep: "#000000" },
      { name: "Pistachio", bg: "#b9e27c", fg: "#1d3a12", deep: "#0f2208" },
    ])
    expect([0, 1, 2, 3, 4].map(nextTheme)).toEqual([1, 2, 3, 0, 1])
    expect(extrusionFor(THEMES[0])).toBe("#c9ad6b")
    expect(extrusionFor(THEMES[1])).toBe("#3d0702")
    expect(extrusionFor(THEMES[2])).toBe("#000000")
    expect(extrusionFor(THEMES[3])).toBe("#0f2208")
  })
})

describe("computeScale", () => {
  it("stacks below 768px with no scale", () => {
    expect(computeScale(390, 844)).toEqual({ k: 1, headerH: 64, mobile: true, narrow: true })
    expect(computeScale(767, 900)).toEqual({ k: 1, headerH: 64, mobile: true, narrow: true })
  })

  it("uses a 64px header and a scaled stage between 768 and 899", () => {
    const r = computeScale(768, 700)
    expect(r).toEqual({ k: 768 / 1344, headerH: 64, mobile: false, narrow: true })
    const r2 = computeScale(850, 600)
    expect(r2.narrow).toBe(true)
    expect(r2.headerH).toBe(64)
    expect(r2.k).toBeCloseTo(Math.min(850 / 1344, (600 - 64) / 668), 10)
  })

  it("fits the whole hero at 1440x700 and 1920x950", () => {
    const r = computeScale(1440, 700)
    expect(r.mobile).toBe(false)
    expect(r.narrow).toBe(false)
    expect(r.k).toBeCloseTo(700 / 756, 10)
    expect(r.headerH).toBeCloseTo(88 * (700 / 756), 10)
    expect(r.headerH + 668 * r.k).toBeCloseTo(700, 8)

    const r2 = computeScale(1920, 950)
    expect(r2.k).toBeCloseTo(950 / 756, 10)
    expect(r2.headerH).toBeCloseTo(88 * (950 / 756), 10)
    expect(r2.headerH + 668 * r2.k).toBeCloseTo(950, 8)
  })

  it("clamps the header to 64px and computes k from the remaining height on short viewports", () => {
    const r = computeScale(900, 600)
    expect(r.headerH).toBe(64)
    expect(r.narrow).toBe(false)
    expect(r.k).toBeCloseTo(900 / 1344, 10)
    expect(r.headerH + 668 * r.k).toBeLessThanOrEqual(600)

    const r2 = computeScale(900, 400)
    expect(r2.k).toBeGreaterThan(0)
    expect(r2.k).toBeCloseTo((400 - 64) / 668, 10)
  })
})
