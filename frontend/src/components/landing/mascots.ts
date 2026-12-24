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

/** Every local mascot not used in the hero goes in the marquee strip, each exactly once. */
export const MARQUEE_FILES = [
  "a1.webp",
  "a2.webp",
  "a4.webp",
  "b1.webp",
  "b3.webp",
  "b8.webp",
  "s0.webp",
  "s1.webp",
  "s2.webp",
  "files.png",
  "keywords_tag.png",
  "laptop.png",
  "lens.png",
  "offer_letter.png",
  "paranthesis.png",
  "pen.png",
  "shining_star.png",
  "suitcase.png",
] as const

const heroFiles = new Set<string>(Object.values(HERO_MASCOT_FILES))
const marqueeSource = [...MARQUEE_FILES, ...allNames.filter((name) => !heroFiles.has(name) && !(MARQUEE_FILES as readonly string[]).includes(name))]

export const MARQUEE_MASCOTS: { name: string; src: string }[] = marqueeSource
  .filter((name) => !heroFiles.has(name))
  .map((name) => ({ name, src: byName[name] ?? "" }))

export const ALL_MASCOT_FILES = allNames
