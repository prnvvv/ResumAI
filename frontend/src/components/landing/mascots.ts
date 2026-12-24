// Local mascot assets, loaded eagerly with Vite's glob import so no remote URLs are needed.
const modules = import.meta.glob("../../assets/bunkum/*", {
  eager: true,
  import: "default",
}) as Record<string, string>

const byName: Record<string, string> = {}
for (const [path, src] of Object.entries(modules)) {
  const name = path.split("/").pop()
  if (name) byName[name] = src
}

const allNames = Object.keys(byName).sort()

function pick(preferred: string): string {
  if (byName[preferred]) return byName[preferred]
  const fallback = allNames[0]
  return fallback ? byName[fallback] : ""
}

/** Preferred file for each hero slot. Missing files fall back to the first local mascot. */
export const HERO_MASCOT_FILES = {
  topR: "neck_tie.png",
  besideS: "paper_clip.png",
  onAI: "pink_pages.png",
  gerald: "coffee_mug.png",
  inU: "idea_bulb.png",
  inMV: "brain.png",
} as const

export type HeroSlot = keyof typeof HERO_MASCOT_FILES

export const HERO_MASCOTS: Record<HeroSlot, { file: string; src: string }> = {
  topR: { file: HERO_MASCOT_FILES.topR, src: pick(HERO_MASCOT_FILES.topR) },
  besideS: { file: HERO_MASCOT_FILES.besideS, src: pick(HERO_MASCOT_FILES.besideS) },
  onAI: { file: HERO_MASCOT_FILES.onAI, src: pick(HERO_MASCOT_FILES.onAI) },
  gerald: { file: HERO_MASCOT_FILES.gerald, src: pick(HERO_MASCOT_FILES.gerald) },
  inU: { file: HERO_MASCOT_FILES.inU, src: pick(HERO_MASCOT_FILES.inU) },
  inMV: { file: HERO_MASCOT_FILES.inMV, src: pick(HERO_MASCOT_FILES.inMV) },
}

/** Cutout mascots placed around the footer: three peek over its edge, three live inside it. */
export const FOOTER_MASCOT_FILES = {
  peekFiles: "files.png",
  peekPen: "pen.png",
  peekLens: "lens.png",
  letter: "offer_letter.png",
  star: "shining_star.png",
  suitcase: "suitcase.png",
} as const

export type FooterSlot = keyof typeof FOOTER_MASCOT_FILES

export const FOOTER_MASCOTS: Record<FooterSlot, { file: string; src: string }> = {
  peekFiles: { file: FOOTER_MASCOT_FILES.peekFiles, src: pick(FOOTER_MASCOT_FILES.peekFiles) },
  peekPen: { file: FOOTER_MASCOT_FILES.peekPen, src: pick(FOOTER_MASCOT_FILES.peekPen) },
  peekLens: { file: FOOTER_MASCOT_FILES.peekLens, src: pick(FOOTER_MASCOT_FILES.peekLens) },
  letter: { file: FOOTER_MASCOT_FILES.letter, src: pick(FOOTER_MASCOT_FILES.letter) },
  star: { file: FOOTER_MASCOT_FILES.star, src: pick(FOOTER_MASCOT_FILES.star) },
  suitcase: { file: FOOTER_MASCOT_FILES.suitcase, src: pick(FOOTER_MASCOT_FILES.suitcase) },
}

export const ALL_MASCOT_FILES = allNames
