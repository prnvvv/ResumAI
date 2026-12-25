import { describe, expect, it } from "vitest"
import {
  BASE,
  CELLS,
  CENTRES,
  DESIGN_W,
  FAR,
  HEADER_H,
  HERO_H,
  HERO_TOP,
  LET_GO,
  LOOK,
  LOOK_RANGE,
  MAX,
  NEAR,
  PAD,
  SPIN,
  STAGE_H,
  T,
  TAU_LETTER,
  TAU_LOOK,
  THEMES,
  TOTAL_H,
  WORD,
  WORD_TOP,
  approach,
  cellMid,
  cellX,
  computeScale,
  glyph,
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
    expect(WORD.join("")).toBe("RESUMAI")
    expect(T).toBe(30)
    expect(CELLS).toEqual([192, 165, 187, 187, 235, 208, 30])
    expect(PAD).toBe(16)
    expect(WORD_TOP).toBe(160)
    expect(BASE).toBe(346)
    expect(MAX).toBe(156)
    expect(NEAR).toBe(0.139)
    expect(FAR).toBe(0.462)
    expect(TAU_LETTER).toBe(105)
    expect(DESIGN_W).toBe(1344)
    expect(STAGE_H).toBe(756)
    expect(HERO_TOP).toBe(26)
    expect(HERO_H).toBe(730)
    expect(HEADER_H).toBe(88)
    expect(TOTAL_H).toBe(818)
    expect(LOOK).toBe(40)
    expect(LOOK_RANGE).toBe(430)
    expect(TAU_LOOK).toBe(320)
    expect(SPIN).toBe(6)
    expect(LET_GO).toBe(5)
  })

  it("lays the seven letters across the stage with even side margins", () => {
    expect(cellX(0)).toBe(16)
    expect(WORD.reduce((sum, _, i) => sum + CELLS[i], 0) + 18 * (WORD.length - 1)).toBe(1312)
    expect(CENTRES).toEqual(WORD.map((_, i) => cellMid(i)))
    expect(CENTRES[0]).toBe(112)
    expect(CENTRES[6]).toBe(1313)
    for (const c of CENTRES) expect(c).toBeGreaterThan(0)
  })
})

describe("helpers", () => {
  it("approaches and rounds", () => {
    expect(approach(0, 10, 0, 100)).toBe(0)
    expect(approach(0, 100, 100, 105)).toBeCloseTo(100 * (1 - Math.exp(-100 / 105)), 8)
    expect(round1(12.345)).toBe(12.3)
    expect(round1(-0.04)).toBe(-0)
  })
})

describe("wordmark stem stretch", () => {
  it("pulls fully near a letter centre and rests beyond FAR", () => {
    expect(pullAt(0, DESIGN_W)).toBe(1)
    expect(pullAt(NEAR * DESIGN_W - 5, DESIGN_W)).toBe(1)
    expect(pullAt(NEAR * DESIGN_W + 5, DESIGN_W)).toBeLessThan(1)
    expect(pullAt(FAR * DESIGN_W, DESIGN_W)).toBe(0)
    expect(pullAt(DESIGN_W, DESIGN_W)).toBe(0)
    expect(pullAt(0, 0)).toBe(0)
    // decays monotonically between NEAR and FAR
    let prev = 1
    for (let d = NEAR * DESIGN_W; d <= FAR * DESIGN_W; d += 10) {
      const next = pullAt(d, DESIGN_W)
      expect(next).toBeLessThanOrEqual(prev + 1e-12)
      prev = next
    }
  })

  it("stretches the nearest letter most and rests everyone when nobody points", () => {
    const out = Array(WORD.length).fill(99)
    stretchTargets(null, out)
    expect(out).toEqual(WORD.map(() => 0))

    stretchTargets(CENTRES[2], out)
    expect(out[2]).toBeCloseTo(MAX, 10)
    expect(out[2]).toBeGreaterThan(out[1])
    expect(out[1]).toBeGreaterThan(out[0])

    stretchTargets(CENTRES[2] + DESIGN_W * 2, out)
    expect(out.every((v) => v === 0)).toBe(true)
  })

  it("draws every letter as a stroked primitive path, never a font", () => {
    expect(glyphs).toHaveLength(WORD.length)
    for (const make of glyphs) {
      for (const e of [0, 20, MAX]) {
        const d = make(e)
        expect(d.length).toBeGreaterThan(4)
        expect(d).toMatch(/^[M V H L A 0-9.\-]+$/)
        expect(d).not.toMatch(/[a-zCZQST]/)
      }
      expect(make(MAX)).not.toBe(make(0))
    }
    expect(glyph("I", 1298, 30, BASE, BASE)).toBe("M1313 0V346")
    expect(glyph("I", 1298, 30, BASE + MAX, BASE)).toBe(`M1313 0V${BASE + MAX}`)
    expect(glyph("?", 0, 100, BASE, BASE)).toBe("")
  })

  it("moves only stems: bowls, crossbars and valleys stay pinned to the resting height", () => {
    // I: the whole letter is one stem
    expect(glyphs[0](0)).not.toBe(glyphs[0](MAX))

    // R: the bowl segment between the first and second stem moves is identical
    const r0 = glyphs[0](0).split("M")
    const r1 = glyphs[0](MAX).split("M")
    expect(r0[2]).toBe(r1[2])
    expect(r0[1]).toContain(`V${BASE}`)
    expect(r1[1]).toContain(`V${BASE + MAX}`)

    // E: middle bar stays at 179.3 while the bottom bar rides the stem down
    expect(glyphs[1](0)).toContain("M241 179.3H365")
    expect(glyphs[1](MAX)).toContain("M241 179.3H365")
    expect(glyphs[1](0)).toContain("M241 331H391")
    expect(glyphs[1](MAX)).toContain(`M241 ${BASE + MAX - T / 2}H391`)

    // A: crossbar y stays pinned at 217.2 while its legs reach further down
    expect(glyphs[5](0)).toContain(" 217.2H")
    expect(glyphs[5](MAX)).toContain(" 217.2H")
    expect(glyphs[5](0)).not.toBe(glyphs[5](MAX))
  })
})

describe("card look and Gerald's pendulum", () => {
  it("rests when the pointer is on the card or beyond its noticing range", () => {
    expect(lookAt(0, 0)).toEqual({ rx: 0, ry: 0 })
    expect(lookAt(LOOK_RANGE, 0)).toEqual({ rx: 0, ry: 0 })
    expect(lookAt(0, -LOOK_RANGE - 50)).toEqual({ rx: 0, ry: 0 })
    expect(lookAt(4000, 4000)).toEqual({ rx: 0, ry: 0 })
  })

  it("leans gently toward a nearby pointer and never past LOOK", () => {
    const right = lookAt(220, 0)
    expect(right.rx).toBe(0)
    expect(right.ry).toBeGreaterThan(0)
    const down = lookAt(0, 220)
    expect(down.ry).toBe(0)
    expect(down.rx).toBeLessThan(0)
    const upLeft = lookAt(-220, -220)
    expect(upLeft.rx).toBeGreaterThan(0)
    expect(upLeft.ry).toBeLessThan(0)

    // peaks near the card and fades farther out: far less sensitive than a full-stage look
    expect(Math.abs(lookAt(200, 0).ry)).toBeGreaterThan(Math.abs(lookAt(420, 0).ry))
    for (let a = 0; a < 360; a += 15) {
      for (const dx of [30, 90, 160, 240, 320, 400]) {
        const p = lookAt(Math.cos((a * Math.PI) / 180) * dx, Math.sin((a * Math.PI) / 180) * dx)
        expect(Math.hypot(p.rx, p.ry)).toBeLessThanOrEqual(LOOK)
      }
    }
    // the old full-stage 175 degree flip is gone: a pointer on the header barely matters
    expect(Math.abs(lookAt(0, -500).rx)).toBeLessThan(LOOK)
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
      { name: "Cobalt", bg: "#2731e8", fg: "#ffe98a", deep: "#0d137a" },
      { name: "Tomato", bg: "#ff4a2e", fg: "#6e0d05", deep: "#3d0702" },
      { name: "Night", bg: "#0c0c10", fg: "#f6f1e3", deep: "#000000" },
      { name: "Pistachio", bg: "#b9e27c", fg: "#1d3a12", deep: "#0f2208" },
    ])
    expect([0, 1, 2, 3, 4].map(nextTheme)).toEqual([1, 2, 3, 0, 1])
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
    expect(r2.k).toBeCloseTo(Math.min(850 / 1344, (600 - 64) / HERO_H), 10)
  })

  it("fits header + whole hero (mascots included) at 1440x700 and 1920x950", () => {
    const r = computeScale(1440, 700)
    expect(r.mobile).toBe(false)
    expect(r.narrow).toBe(false)
    expect(r.k).toBeCloseTo(700 / TOTAL_H, 10)
    expect(r.headerH).toBeCloseTo(HEADER_H * (700 / TOTAL_H), 10)
    expect(r.headerH + HERO_H * r.k).toBeCloseTo(700, 8)

    const r2 = computeScale(1920, 950)
    expect(r2.k).toBeCloseTo(950 / TOTAL_H, 10)
    expect(r2.headerH).toBeCloseTo(HEADER_H * (950 / TOTAL_H), 10)
    expect(r2.headerH + HERO_H * r2.k).toBeCloseTo(950, 8)

    // 1440x900 is width-limited: the wordmark spans the full 1440 width
    const r3 = computeScale(1440, 900)
    expect(r3.k).toBeCloseTo(1440 / 1344, 10)
    expect(r3.headerH + HERO_H * r3.k).toBeLessThanOrEqual(900)
  })

  it("clamps the header to 64px and computes k from the remaining height on short viewports", () => {
    const r = computeScale(900, 600)
    expect(r.headerH).toBe(64)
    expect(r.narrow).toBe(false)
    expect(r.k).toBeCloseTo(900 / 1344, 10)
    expect(r.headerH + HERO_H * r.k).toBeLessThanOrEqual(600)

    const r2 = computeScale(900, 400)
    expect(r2.k).toBeGreaterThan(0)
    expect(r2.k).toBeCloseTo((400 - 64) / HERO_H, 10)
  })
})
