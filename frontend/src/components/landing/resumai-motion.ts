// Pure geometry, physics and theme helpers for the ResumAI landing hero.
// Interactions adapted from Bunkum Wordmark Hero by @kedhareswer.

export const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x)

/** Frame-rate independent approach toward a target (tau in ms): a smooth exponential ease with no overshoot. */
export const approach = (cur: number, target: number, dt: number, tau: number) =>
  target + (cur - target) * Math.exp(-Math.max(0, dt) / tau)

export const round1 = (n: number) => Math.round(n * 10) / 10

// ---- design stage: 1344 x 756 SVG/design space.
// The top 26 units (room for mascots perched on the wordmark) sit above the old crop, so mascots
// stay fully in view below the header; the bottom still lands at 756. The design header adds 88
// units, so header + hero = 88 + 730 = 818 units scale to fit the viewport.
export const DESIGN_W = 1344
export const STAGE_H = 756
export const HERO_TOP = 26
export const HERO_H = STAGE_H - HERO_TOP
export const HEADER_H = 88
export const TOTAL_H = HEADER_H + HERO_H

// ---- wordmark: flat outline letters whose straight stems lengthen toward the pointer.
// The wordmark is NOT a font: every letter is a stroked path built below from M/V/H/L/A primitives.
export const WORD = ["R", "E", "S", "U", "M", "A", "I"] as const
/** Stem thickness, viewBox units. Constant across every letter and every stretch. */
export const T = 30
/** Letter cell widths, viewBox units. The I cell is the bare stem. */
export const CELLS = [192, 165, 187, 187, 235, 208, 30] as const
export const GAP = 18
export const PAD =
  (DESIGN_W - (CELLS.reduce((a, b) => a + b, 0) + GAP * (CELLS.length - 1))) / 2
export const cellX = (i: number) =>
  PAD + CELLS.slice(0, i).reduce((a, b) => a + b, 0) + GAP * i
export const cellMid = (i: number) => cellX(i) + CELLS[i] / 2
/** x of each letter's centre in design units; pointer pull is measured from here. */
export const CENTRES: readonly number[] = WORD.map((_, i) => cellMid(i))
/** Top edge of the wordmark in design units. Letters hang from here. */
export const WORD_TOP = 160
/** Resting letter height, viewBox units (before any stretch). */
export const BASE = 346
/** Extra stem length at full pull, viewBox units. */
export const MAX = 156
/** Full stretch within 0.139 of the design width from a letter's centre, back to rest by 0.462. */
export const NEAR = 0.139
export const FAR = 0.462
/** Plain exponential easing, tau 105 ms, no overshoot. */
export const TAU_LETTER = 105

/** Returns 0..1 pull for a letter whose centre is d px from the pointer, in a viewport W px wide. */
export const pullAt = (d: number, W: number) =>
  W > 0 ? clamp01((FAR * W - Math.abs(d)) / ((FAR - NEAR) * W)) : 0

/** Extra stem-length target (0..MAX) for a pointer at design x px (null: nobody pointing). */
export function stretchTargets(px: number | null, out: number[]) {
  for (let i = 0; i < WORD.length; i++) {
    out[i] = px === null ? 0 : MAX * pullAt(CENTRES[i] - px, DESIGN_W)
  }
  return out
}

const f = (n: number) => (Math.round(n * 10) / 10).toString()

/**
 * One letter as a monoline outline path in viewBox units. The path is the stroke centreline:
 * render it with fill:none, stroke-width T, butt caps and miter joins. Only the straight
 * stems lengthen as h grows; bowls, junctions and the crossbars stay pinned to the resting
 * height, so a stretched letter still reads as itself.
 */
export function glyph(ch: string, ox: number, w: number, h: number, base: number): string {
  h = Math.max(h, base)
  const a = ox + T / 2
  const b = ox + w - T / 2
  const top = T / 2
  const bot = h - T / 2
  const bb = base - T / 2
  const r = (b - a) / 2
  switch (ch) {
    case "R": {
      const m = top + (bb - top) * 0.5
      const ru = Math.min(r, (m - top) / 2)
      const legX = a + (b - a) * 0.56
      return (
        "M" + f(a) + " 0V" + f(h) +
        "M" + f(a) + " " + f(top) + "H" + f(b - ru) +
        "A" + f(ru) + " " + f(ru) + " 0 0 1 " + f(b) + " " + f(top + ru) +
        "V" + f(m - ru) +
        "A" + f(ru) + " " + f(ru) + " 0 0 1 " + f(b - ru) + " " + f(m) +
        "H" + f(a) +
        "M" + f(legX) + " " + f(m) + "L" + f(b) + " " + f(h)
      )
    }
    case "E": {
      const m = top + (bb - top) * 0.52
      return (
        "M" + f(a) + " 0V" + f(h) +
        "M" + f(a) + " " + f(top) + "H" + f(ox + w) +
        "M" + f(a) + " " + f(m) + "H" + f(ox + w - 26) +
        "M" + f(a) + " " + f(bot) + "H" + f(ox + w)
      )
    }
    case "S": {
      const rx = (b - a) / 2
      const ry = (bb - top) / 4
      const mid = (a + b) / 2
      const cy1 = top + ry
      const cy2 = bot - ry
      return (
        "M" + f(b) + " " + f(cy1) +
        "A" + f(rx) + " " + f(ry) + " 0 1 0 " + f(mid) + " " + f(cy1 + ry) +
        "A" + f(rx) + " " + f(ry) + " 0 1 1 " + f(mid - 0.866 * rx) + " " + f(cy2 + 0.5 * ry)
      )
    }
    case "U":
      return (
        "M" + f(a) + " 0V" + f(bot - r) +
        "A" + f(r) + " " + f(r) + " 0 0 0 " + f(b) + " " + f(bot - r) +
        "V0"
      )
    case "M": {
      const v = top + (bb - top) * 0.56
      const mid = (a + b) / 2
      return (
        "M" + f(a) + " " + f(h) + "V" + f(top) +
        "L" + f(mid) + " " + f(v) +
        "L" + f(b) + " " + f(top) + "V" + f(h) +
        "M" + f(a) + " " + f(top) + "V0M" + f(b) + " " + f(top) + "V0"
      )
    }
    case "A": {
      const mid = (a + b) / 2
      const fh = 9
      const m = top + (bb - top) * 0.64
      const k = (h - m) / (h - top)
      const xl = a + (mid - fh - a) * k
      const xr = b + (mid + fh - b) * k
      return (
        "M" + f(a) + " " + f(h) +
        "L" + f(mid - fh) + " " + f(top) +
        "H" + f(mid + fh) +
        "L" + f(b) + " " + f(h) +
        "M" + f(xl) + " " + f(m) + "H" + f(xr)
      )
    }
    case "I": {
      const mid = (a + b) / 2
      return "M" + f(mid) + " 0V" + f(h)
    }
  }
  return ""
}

/** Resting (unstretched) path for every letter: `glyphs[i](e)` with e extra stem length. */
export const glyphs: ((e: number) => string)[] = WORD.map((ch, i) => (e: number) =>
  glyph(ch, cellX(i), CELLS[i], BASE + e, BASE),
)

// ---- resume card: leans gently toward a nearby pointer, and idles round on its own
/** Peak lean toward the pointer, in degrees. */
export const LOOK = 40
/** Pointer distance (design px from the card centre) beyond which the card ignores the pointer. */
export const LOOK_RANGE = 430
export const TAU_LOOK = 320
export const SPIN = 6

/**
 * Pointer look: dx/dy are design px from the card centre. The card leans toward the pointer
 * only while it is close, peaks around half the range, and eases back to a neutral idle farther
 * away, so moving around the wordmark does not flip it.
 */
export function lookAt(dx: number, dy: number) {
  const d = Math.hypot(dx, dy)
  if (!(d > 0) || d >= LOOK_RANGE) return { rx: 0, ry: 0 }
  const near = 1 - d / LOOK_RANGE
  const falloff = near * near * (3 - 2 * near) // smoothstep
  const k = (d / LOOK_RANGE) * falloff * 2.9
  const rx = -LOOK * (dy / d) * k
  const ry = LOOK * (dx / d) * k
  return { rx: rx || 0, ry: ry || 0 }
}

/** Gerald (the coffee mug hanging from the A): a gently damped pendulum, in radians. */
export function pendulum(a: number, w: number, dtMs: number): [number, number] {
  let t = Math.min(64, Math.max(0, dtMs)) / 1000
  while (t > 0) {
    const h = Math.min(t, 1 / 120)
    w += (-11 * Math.sin(a) - 1.4 * w) * h
    a += w * h
    t -= h
  }
  return [a, w]
}
export const LET_GO = 5
/** Every LET_GO-th poke makes the mug let go. */
export const letsGo = (pokes: number) => pokes > 0 && pokes % LET_GO === 0

// ---- themes: the flower badge cycles them instantly
export type Theme = { name: string; bg: string; fg: string; deep: string }
export const THEMES: readonly Theme[] = [
  { name: "Cobalt", bg: "#2251d6", fg: "#fde48a", deep: "#14224d" },
  { name: "Tomato", bg: "#ff4a2e", fg: "#6e0d05", deep: "#3d0702" },
  { name: "Night", bg: "#0c0c10", fg: "#f6f1e3", deep: "#000000" },
  { name: "Pistachio", bg: "#b9e27c", fg: "#1d3a12", deep: "#0f2208" },
]
export const nextTheme = (i: number) => (i + 1) % THEMES.length

// ---- responsive scale
export type ScaleResult = { k: number; headerH: number; mobile: boolean; narrow: boolean }

/**
 * Below 768px there is no stage scaling (mobile stack).
 * Desktop: header (88 units) + hero (730 units) = 818 units scaled to fit the viewport; the header
 * is never shorter than 64px, in which case k is recomputed from the remaining height.
 */
export function computeScale(W: number, H: number): ScaleResult {
  const narrow = W < 900
  if (W < 768) {
    return { k: 1, headerH: 64, mobile: true, narrow: true }
  }
  const kFull = Math.min(W / DESIGN_W, H / TOTAL_H)
  if (narrow) {
    const k = Math.min(W / DESIGN_W, (H - 64) / HERO_H)
    return { k: Math.max(0, k), headerH: 64, mobile: false, narrow: true }
  }
  if (HEADER_H * kFull >= 64) {
    return { k: kFull, headerH: HEADER_H * kFull, mobile: false, narrow: false }
  }
  const k = Math.min(W / DESIGN_W, (H - 64) / HERO_H)
  return { k: Math.max(0, k), headerH: 64, mobile: false, narrow: false }
}
