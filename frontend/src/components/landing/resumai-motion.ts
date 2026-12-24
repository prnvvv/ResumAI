// Pure geometry, physics and theme helpers for the ResumAI landing hero.
// Interactions adapted from Bunkum Wordmark Hero by @kedhareswer.

export const clamp01 = (x: number) => (x < 0 ? 0 : x > 1 ? 1 : x)

/** Frame-rate independent approach toward a target (tau in ms): a smooth exponential ease with no overshoot. */
export const approach = (cur: number, target: number, dt: number, tau: number) =>
  target + (cur - target) * Math.exp(-Math.max(0, dt) / tau)

export const round1 = (n: number) => Math.round(n * 10) / 10

// ---- wordmark: flat letters whose stems lengthen toward the pointer
export const WORD = ["R", "E", "S", "U", "M", "A", "I"] as const
export const CENTRES = [106, 284, 482, 672, 888, 1104, 1259] as const
export const DESIGN_W = 1344
export const STAGE_H = 756
export const HERO_H = 668
/** Extra stem length at full pull, in design units. */
export const MAX = 70
/** Full stretch within 0.139 of the design width from a letter's centre, back to rest by 0.462. */
export const NEAR = 0.139
export const FAR = 0.462
/** Plain exponential easing, tau 105 ms, no overshoot. */
export const TAU_LETTER = 105

/** Returns 0..1 depending on the distance between the pointer and a letter centre. */
export const pullAt = (d: number, W: number) =>
  W > 0 ? clamp01((FAR * W - Math.abs(d)) / ((FAR - NEAR) * W)) : 0

/** Extra length targets for a pointer at design x px (null: nobody is pointing). */
export function stretchTargets(px: number | null, out: number[]) {
  for (let i = 0; i < WORD.length; i++) {
    out[i] = px === null ? 0 : MAX * pullAt(CENTRES[i] - px, DESIGN_W)
  }
  return out
}

/**
 * Tested letter outlines. `e` is the extra stem length (0..MAX) added to the descending stems.
 * Copy these exactly: they are the ResumAI wordmark.
 */
export const glyphs: ((e: number) => string)[] = [
  (e) =>
    `M17 184H125C172 184 196 217 196 265C196 305 180 332 152 345L200 ${440 + e}L147 ${465 + e}L92 ${355 + e}H80V${450 + e}H17Z M80 245V297H118C141 297 141 245 118 245Z`,
  (e) => `M213 183H355V243H275V281H343V342H275V${460 + e}H355V${525 + e}H213Z`,
  (e) =>
    `M540 183V244H470C452 244 452 272 470 275C530 285 570 320 570 380V${540 + e}C570 ${595 + e} 535 ${625 + e} 480 ${625 + e}H425V${560 + e}H490C502 ${560 + e} 508 ${552 + e} 508 ${540 + e}V385C508 368 500 362 480 358C420 350 394 320 394 265C394 215 425 183 475 183Z`,
  (e) =>
    `M578 183H641V${590 + e}C641 ${632 + e} 703 ${632 + e} 703 ${590 + e}V183H766V${590 + e}C766 ${645 + e} 730 ${680 + e} 672 ${680 + e}C614 ${680 + e} 578 ${645 + e} 578 ${590 + e}Z`,
  (e) => `M774 183H837V205L888 274L940 205V183H1003V${680 + e}H940V300L888 375L837 300V${680 + e}H774Z`,
  (e) =>
    `M1010 ${595 + e}V275C1010 220 1050 183 1104 183C1158 183 1198 220 1198 275V${595 + e}H1135V369H1073V${595 + e}Z M1073 306H1135V275C1135 235 1073 235 1073 275Z`,
  (e) => `M1228 183H1290V${508 + e}H1228Z`,
]

// ---- resume card: turns to look at the pointer, and idles round on its own
export const LOOK = 175
export const TAU_LOOK = 300
export const SPIN = 6
export const lookAt = (nx: number, ny: number) => ({
  rx: -LOOK * Math.max(-1, Math.min(1, ny)),
  ry: LOOK * Math.max(-1, Math.min(1, nx)),
})

/** Gerald (the coffee mug riding under the A): a gently damped pendulum, in radians. */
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
/** Every LET_GO-th poke makes the mug lets go. */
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
export const extrusionFor = (theme: Theme) => (theme.name === "Cobalt" ? "#c9ad6b" : theme.deep)

// ---- responsive scale
export type ScaleResult = { k: number; headerH: number; mobile: boolean; narrow: boolean }

/**
 * Below 768px there is no stage scaling (mobile stack).
 * Desktop: header is 88*k tall but never shorter than 64px; hero is 668*k.
 */
export function computeScale(W: number, H: number): ScaleResult {
  const narrow = W < 900
  if (W < 768) {
    return { k: 1, headerH: 64, mobile: true, narrow: true }
  }
  const kFull = Math.min(W / DESIGN_W, H / STAGE_H)
  if (narrow) {
    const k = Math.min(W / DESIGN_W, (H - 64) / HERO_H)
    return { k: Math.max(0, k), headerH: 64, mobile: false, narrow: true }
  }
  if (88 * kFull >= 64) {
    return { k: kFull, headerH: 88 * kFull, mobile: false, narrow: false }
  }
  const k = Math.min(W / DESIGN_W, (H - 64) / HERO_H)
  return { k: Math.max(0, k), headerH: 64, mobile: false, narrow: false }
}
