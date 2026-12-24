import {
  useEffect,
  useId,
  useRef,
  useState,
  type CSSProperties,
  type DragEvent as ReactDragEvent,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
} from "react"
import ResumeCard from "./ResumeCard"
import { HERO_MASCOTS } from "./mascots"
import {
  BASE,
  DESIGN_W,
  HERO_H,
  HERO_TOP,
  SPIN,
  T,
  TAU_LETTER,
  TAU_LOOK,
  WORD,
  WORD_TOP,
  approach,
  glyphs,
  letsGo,
  lookAt,
  pendulum,
  round1,
  stretchTargets,
} from "./resumai-motion"
import { navigate } from "@/pages/auth/router"
import { setPendingResumeFile } from "./pendingFile"

// Interactions adapted from Bunkum Wordmark Hero by @kedhareswer.

type El = SVGElement | HTMLElement

type HeroState = {
  // Wordmark stem stretch: current extra length and its target per letter.
  e: number[]
  tg: number[]
  rx: number
  ry: number
  spin: number
  // Gerald the coffee mug
  ga: number
  gw: number
  pokes: number
  fall: number
  fy: number
  fvy: number
  fr: number
  hy: number
  px: number
  py: number
  over: boolean
  touching: boolean
  touchId: number | null
  label: string
  magnet: HTMLElement | null
  magnetBox: DOMRect | null
  fine: boolean
  still: boolean
  visible: boolean
  raf: number
  last: number
  cache: WeakMap<object, Record<string, string>>
}

function createInitialState(): HeroState {
  return {
    e: glyphs.map(() => 0),
    tg: glyphs.map(() => 0),
    rx: 0,
    ry: 0,
    spin: 0,
    ga: 0.12,
    gw: 0,
    pokes: 0,
    fall: 0,
    fy: 0,
    fvy: 0,
    fr: 0,
    hy: 0,
    px: -1,
    py: -1,
    over: false,
    touching: false,
    touchId: null,
    label: "",
    magnet: null,
    magnetBox: null,
    fine: false,
    still: false,
    visible: true,
    raf: 0,
    last: 0,
    cache: new WeakMap(),
  }
}

type ResumAIHeroProps = {
  /** Scale of the design stage (desktop and two-column narrow layouts). */
  k: number
  /** Below 768px the hero stacks instead of scaling the stage. */
  mobile: boolean
  /** Shows the root-level toast. */
  say: (text: string) => void
}

const YELLOW_STARS: readonly (readonly [number, number, number])[] = [
  [62, 252, 18],
  [1148, 312, 16],
  [466, 614, 14],
  [1104, 616, 15],
]
const OUTLINE_STARS: readonly (readonly [number, number, number])[] = [
  [208, 318, 15],
  [1300, 606, 15],
]
const LAVENDER_STARS: readonly (readonly [number, number, number])[] = [
  [886, 502, 15],
  [898, 514, 9],
]
const FAINT_STARS: readonly (readonly [number, number, number])[] = [
  [610, 562, 12],
  [1288, 634, 46],
]

/** Gerald hangs from the outer bottom corner of the A's right leg; he rides its stretch. */
const GERALD_PIVOT: readonly [number, number] = [1265, WORD_TOP + BASE]
/** Index of the A in WORD; its stretched height moves Gerald with the leg. */
const A_INDEX = WORD.indexOf("A")

/**
 * Three cutout mascots sit on top of the wordmark's upper edge, in front of the letters.
 * Boxes are viewBox px, slightly larger than the original mockup cutouts; the bottom edge
 * overlaps the top bar so each one visibly perches on the stroke.
 */
const BOOP_MASCOTS: readonly {
  name: string
  src: string
  x: number
  y: number
  w: number
  h: number
  label: string
  delay: string
}[] = [
  { name: "neck_tie", src: HERO_MASCOTS.topR.src, x: 44, y: 40, w: 134, h: 134, label: "Boop the necktie mascot", delay: "a" },
  { name: "idea_bulb", src: HERO_MASCOTS.inU.src, x: 660, y: 62, w: 104, h: 112, label: "Boop the idea bulb", delay: "b" },
  { name: "pink_pages", src: HERO_MASCOTS.onAI.src, x: 870, y: 40, w: 126, h: 136, label: "Boop the notes mascot", delay: "c" },
]

/**
 * Dotted arcs radiating from the 3D resume card's centre to the small feature pills.
 * Starts sit under the card; the bead follows each arc from the card outward.
 */
const CARD_LINKS: readonly { id: string; d: string; delay: string; dur: string; dot: string }[] = [
  { id: "score", d: "M668 497Q930 515 856 374", delay: "-0.5s", dur: "2.6s", dot: "0.85s" },
  { id: "scan", d: "M668 497Q588 478 506 422", delay: "-1.7s", dur: "2.9s", dot: "1s" },
  { id: "ok", d: "M668 497Q762 548 813 476", delay: "-1.1s", dur: "2.3s", dot: "0.8s" },
  { id: "drop", d: "M668 497Q710 715 818 634", delay: "-2.1s", dur: "3.1s", dot: "1.05s" },
  { id: "optimized", d: "M668 497Q594 706 556 668", delay: "-0.2s", dur: "3s", dot: "0.95s" },
]

function starPath(size: number): string {
  const c = size / 2
  const k = size * 0.075
  const s = size
  return (
    `M${c} 0C${c + k} ${s * 0.34} ${s * 0.66} ${c - k} ${s} ${c}` +
    `C${s * 0.66} ${c + k} ${c + k} ${s * 0.66} ${c} ${s}` +
    `C${c - k} ${s * 0.66} ${s * 0.34} ${c + k} 0 ${c}` +
    `C${s * 0.34} ${c - k} ${c - k} ${s * 0.34} ${c} 0Z`
  )
}

function Star({
  x,
  y,
  size,
  fill,
  stroke,
  delay,
  duration,
}: {
  x: number
  y: number
  size: number
  fill: string
  stroke?: string
  delay: number
  duration: number
}) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <g className="rsh-tw" style={{ animationDelay: `${delay}s`, animationDuration: `${duration}s` }}>
        <path
          d={starPath(size)}
          fill={stroke ? "none" : fill}
          stroke={stroke}
          strokeWidth={stroke ? 1.7 : undefined}
          strokeLinejoin="round"
        />
      </g>
    </g>
  )
}

function Burst({ cx, cy }: { cx: number; cy: number }) {
  const ticks = []
  for (let a = 0; a < 360; a += 45) {
    const rad = (a * Math.PI) / 180
    ticks.push(
      <line
        key={a}
        x1={round1(cx + Math.cos(rad) * 4.5)}
        y1={round1(cy + Math.sin(rad) * 4.5)}
        x2={round1(cx + Math.cos(rad) * 9.5)}
        y2={round1(cy + Math.sin(rad) * 9.5)}
      />,
    )
  }
  return (
    <g className="rsh-burst" strokeWidth={2} strokeLinecap="round">
      {ticks}
    </g>
  )
}

function CheckIcon() {
  return (
    <svg className="rsh-check" viewBox="0 0 10 10" width="10" height="10" aria-hidden="true" focusable="false">
      <path d="M1.6 5.4 4 7.8 8.4 2.4" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function SearchIcon() {
  return (
    <svg className="rsh-search" viewBox="0 0 10 10" width="9" height="9" aria-hidden="true" focusable="false">
      <circle cx="4.2" cy="4.2" r="2.9" fill="none" stroke="currentColor" strokeWidth="1.5" />
      <path d="m6.4 6.4 2.6 2.6" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}

function ThemedTagline({ mobile = false }: { mobile?: boolean }) {
  return (
    <p
      className={"rsh-tagline" + (mobile ? " rsh-tagline--mobile" : "")}
      style={mobile ? undefined : ({ left: 68, top: 672, width: 372 } as CSSProperties)}
    >
      <strong>THE WORK IS ALREADY THERE. LET'S MAKE SURE YOUR RESUME SHOWS IT.</strong> — Score your
      resume for ATS fit, clarity and role match, then fix what matters.
    </p>
  )
}

export default function ResumAIHero({ k, mobile, say }: ResumAIHeroProps) {
  const rootRef = useRef<HTMLElement | null>(null)
  // The box whose width maps 1:1 onto the 1344-unit design space (scaled stage or mobile crop).
  const frameRef = useRef<HTMLDivElement | null>(null)
  const lookRef = useRef<HTMLDivElement | null>(null)
  const spinRef = useRef<HTMLDivElement | null>(null)
  const boxRef = useRef<HTMLDivElement | null>(null)
  const geraldRef = useRef<SVGGElement | null>(null)
  const cursorRef = useRef<HTMLDivElement | null>(null)
  const labelRef = useRef<HTMLSpanElement | null>(null)
  const letterRefs = useRef<(SVGPathElement | null)[]>([])

  const stRef = useRef<HeroState>(createInitialState())
  const [dragOver, setDragOver] = useState(false)
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "")
  const glyphId = (i: number) => `rsh-glyph-${uid}-${i}`

  const put = (el: El | null | undefined, prop: string, val: string) => {
    if (!el) return
    const cache = stRef.current.cache
    let m = cache.get(el)
    if (!m) {
      m = {}
      cache.set(el, m)
    }
    if (m[prop] === val) return
    m[prop] = val
    if (prop === "d" || prop === "transform@" || prop === "stroke-width") {
      el.setAttribute(prop === "transform@" ? "transform" : prop, val)
    } else if (prop.charCodeAt(0) === 45) {
      el.style.setProperty(prop, val)
    } else {
      ;(el.style as unknown as Record<string, string>)[prop] = val
    }
  }

  const flag = (el: El | null | undefined, name: string, on: boolean) => {
    if (!el) return
    if (on !== el.hasAttribute(name)) {
      if (on) el.setAttribute(name, "")
      else el.removeAttribute(name)
    }
  }

  const releaseMagnet = () => {
    const st = stRef.current
    const m = st.magnet
    if (m) {
      m.style.transform = ""
      m.removeAttribute("data-near")
    }
    st.magnet = null
    st.magnetBox = null
  }

  const clearLabel = () => {
    const st = stRef.current
    st.label = ""
    if (labelRef.current) labelRef.current.textContent = ""
    flag(cursorRef.current, "data-label", false)
  }

  function schedule() {
    const st = stRef.current
    if (!st.raf && typeof window !== "undefined") {
      st.raf = window.requestAnimationFrame(frame)
    }
  }

  // Single frame loop: reads layout once per frame, then only writes changed values through put().
  function frame(now: number) {
    const st = stRef.current
    st.raf = 0
    const root = rootRef.current
    if (!root) return
    const dt = st.last ? Math.min(64, now - st.last) : 16
    st.last = now

    const rect = root.getBoundingClientRect()
    const frameRect = frameRef.current ? frameRef.current.getBoundingClientRect() : null
    const vh = window.innerHeight || document.documentElement.clientHeight
    const heroUp = rect.bottom > 0 && rect.top < vh
    const pointing = (st.over && st.fine) || st.touching
    let designX: number | null = null
    if (pointing && frameRect && frameRect.width > 0) {
      designX = ((st.px - frameRect.left) / frameRect.width) * DESIGN_W
    }
    const active = pointing && heroUp && !st.still

    let busy = false

    // Wordmark: each straight stem lengthens toward the pointer and eases back to rest.
    stretchTargets(active ? designX : null, st.tg)
    for (let i = 0; i < glyphs.length; i++) {
      st.e[i] = st.still ? st.tg[i] : approach(st.e[i], st.tg[i], dt, TAU_LETTER)
      if (Math.abs(st.e[i] - st.tg[i]) > 0.05) busy = true
      put(letterRefs.current[i], "d", glyphs[i](round1(st.e[i])))
    }

    // Gerald swings from the bottom of the A; every fifth poke makes him let go and climb back.
    if (st.still) {
      st.fall = 0
      st.fy = 0
      st.fvy = 0
      st.fr = 0
      st.hy = 0
    } else if (st.fall > 0) {
      st.fall += dt
      st.fvy += 0.0026 * dt
      st.fy += st.fvy * dt
      st.fr += dt * 0.35
      if (st.fall > 2300) {
        st.fall = 0
        st.fy = 0
        st.fvy = 0
        st.fr = 0
        st.hy = -640
        st.ga = 0.4
        st.gw = 0
      }
      busy = true
    } else {
      st.hy = approach(st.hy, 0, dt, 140)
      const [na, nw] = pendulum(st.ga, st.gw, dt)
      st.ga = na
      st.gw = nw
      if (Math.abs(st.gw) > 0.01 || Math.abs(st.hy) > 0.5) busy = true
    }
    const gy = GERALD_PIVOT[1] + round1(st.e[A_INDEX] || 0) + st.hy + st.fy
    const gr = (st.ga * 180) / Math.PI + st.fr
    put(geraldRef.current, "transform@", `translate(${GERALD_PIVOT[0]} ${round1(gy)}) rotate(${round1(gr)})`)

    // Resume card: idles round on its own and leans only toward a nearby pointer.
    if (!st.still) {
      let look = { rx: 0, ry: 0 }
      const box = boxRef.current
      if (pointing && heroUp && box) {
        const br = box.getBoundingClientRect()
        const k = br.width > 0 ? br.width / 212 : 1
        look = lookAt((st.px - (br.left + br.width / 2)) / k, (st.py - (br.top + br.height / 2)) / k)
      }
      st.rx = approach(st.rx, look.rx, dt, TAU_LOOK)
      st.ry = approach(st.ry, look.ry, dt, TAU_LOOK)
      st.spin = (st.spin + (SPIN * dt) / 1000) % 360
    }
    put(lookRef.current, "transform", `rotateX(${round1(st.rx)}deg) rotateY(${round1(st.ry)}deg)`)
    put(spinRef.current, "transform", `rotateY(${round1(st.spin)}deg)`)
    busy = busy || !st.still

    if (busy && st.visible) schedule()
  }

  // Reduced motion + fine-pointer preference.
  useEffect(() => {
    const rm = window.matchMedia("(prefers-reduced-motion: reduce)")
    const fp = window.matchMedia("(hover: hover) and (pointer: fine)")
    const sync = () => {
      const st = stRef.current
      st.still = rm.matches
      st.fine = fp.matches
      if (!fp.matches) {
        releaseMagnet()
        clearLabel()
      }
      schedule()
    }
    sync()
    rm.addEventListener("change", sync)
    fp.addEventListener("change", sync)
    return () => {
      rm.removeEventListener("change", sync)
      fp.removeEventListener("change", sync)
    }
  }, [])

  // Re-observe the mounted layout; ResizeObserver and IntersectionObserver mirror the Bunkum source.
  useEffect(() => {
    const root = rootRef.current
    if (!root) return
    const st = stRef.current
    st.visible = true
    const measure = () => schedule()
    const ro = new ResizeObserver(measure)
    ro.observe(root)
    const io = new IntersectionObserver((list) => {
      st.visible = list.some((entry) => entry.isIntersecting)
      if (st.visible) schedule()
    })
    io.observe(root)
    const onScroll = () => schedule()
    window.addEventListener("scroll", onScroll, { passive: true })
    schedule()
    return () => {
      ro.disconnect()
      io.disconnect()
      window.removeEventListener("scroll", onScroll)
      if (st.raf) window.cancelAnimationFrame(st.raf)
      st.raf = 0
    }
  }, [mobile])

  // Window-level pointer tracking so the header and the hero share the cursor label and magnets.
  useEffect(() => {
    const closestFrom = (target: Element | null, sel: string) =>
      target && typeof target.closest === "function" ? target.closest(sel) : null
    const syncLabel = (target: Element | null) => {
      const st = stRef.current
      const hit = closestFrom(target, "[data-cursor]")
      const label = hit ? hit.getAttribute("data-cursor") || "" : ""
      if (label !== st.label) {
        st.label = label
        if (labelRef.current) labelRef.current.textContent = label
        flag(cursorRef.current, "data-label", Boolean(label))
      }
    }

    const onMove = (ev: PointerEvent) => {
      const st = stRef.current
      if (ev.pointerType !== "mouse") {
        if (st.touching && ev.pointerId === st.touchId) {
          st.px = ev.clientX
          st.py = ev.clientY
          schedule()
        }
        return
      }
      const target = ev.target as Element | null
      const inside = Boolean(closestFrom(target, "[data-rsh-pointer]"))
      st.px = ev.clientX
      st.py = ev.clientY
      st.over = inside
      if (cursorRef.current && st.fine) {
        cursorRef.current.style.transform = `translate3d(${round1(st.px)}px, ${round1(st.py)}px, 0)`
      }
      if (!inside) {
        if (st.label) clearLabel()
        releaseMagnet()
        schedule()
        return
      }
      syncLabel(target)
      const mag = st.fine && !st.still ? (closestFrom(target, "[data-magnet]") as HTMLElement | null) : null
      if (mag !== st.magnet) {
        releaseMagnet()
        if (mag) {
          st.magnet = mag
          st.magnetBox = mag.getBoundingClientRect()
          mag.setAttribute("data-near", "")
        }
      }
      if (st.magnet && st.magnetBox) {
        const bx = st.magnetBox
        const dx = ev.clientX - (bx.left + bx.width / 2)
        const dy = ev.clientY - (bx.top + bx.height / 2)
        st.magnet.style.transform = `translate(${(dx * 0.22).toFixed(1)}px, ${(dy * 0.32).toFixed(1)}px)`
      }
      schedule()
    }

    const onLeaveAll = () => {
      const st = stRef.current
      st.over = false
      st.touching = false
      st.touchId = null
      clearLabel()
      releaseMagnet()
      schedule()
    }

    const onDown = (ev: PointerEvent) => {
      if (ev.pointerType === "mouse") return
      const st = stRef.current
      const target = ev.target as Element | null
      if (!target || typeof target.closest !== "function" || !target.closest("[data-rsh-pointer]")) return
      st.touching = true
      st.touchId = ev.pointerId
      st.px = ev.clientX
      st.py = ev.clientY
      schedule()
    }

    const onUp = (ev: PointerEvent) => {
      if (ev.pointerType === "mouse") return
      const st = stRef.current
      if (ev.pointerId !== st.touchId) return
      st.touching = false
      st.touchId = null
      schedule()
    }

    // A click can change data-cursor in place (theme flower); re-read it once React has updated the DOM.
    const onClick = (ev: MouseEvent) => {
      const st = stRef.current
      if (!st.fine || !st.over) return
      syncLabel(document.elementFromPoint(ev.clientX, ev.clientY))
    }

    window.addEventListener("pointermove", onMove, { passive: true })
    window.addEventListener("pointerdown", onDown, { passive: true })
    window.addEventListener("pointerup", onUp, { passive: true })
    window.addEventListener("pointercancel", onUp, { passive: true })
    window.addEventListener("click", onClick)
    window.addEventListener("blur", onLeaveAll)
    document.documentElement.addEventListener("pointerleave", onLeaveAll)
    return () => {
      window.removeEventListener("pointermove", onMove)
      window.removeEventListener("pointerdown", onDown)
      window.removeEventListener("pointerup", onUp)
      window.removeEventListener("pointercancel", onUp)
      window.removeEventListener("click", onClick)
      window.removeEventListener("blur", onLeaveAll)
      document.documentElement.removeEventListener("pointerleave", onLeaveAll)
      clearLabel()
      releaseMagnet()
    }
  }, [])

  // ---- mascot interactions
  const poke = () => {
    const st = stRef.current
    if (st.fall > 0) return
    st.pokes += 1
    if (letsGo(st.pokes) && !st.still) {
      st.fall = 1
      st.fvy = -0.55
      say("Spilled it. Back in a second.")
    } else {
      st.gw += (st.pokes % 2 ? 1 : -1) * (2.2 + Math.random())
      if (st.pokes === 3) say("Careful, that coffee is hot.")
    }
    schedule()
  }

  const pokeKey = (ev: ReactKeyboardEvent<SVGGElement>) => {
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault()
      poke()
    }
  }

  const runBoing = (el: Element) => {
    el.removeAttribute("data-boing")
    window.requestAnimationFrame(() => window.requestAnimationFrame(() => el.setAttribute("data-boing", "")))
  }

  const boing = (ev: ReactMouseEvent<SVGGElement>) => runBoing(ev.currentTarget)

  const boingKey = (ev: ReactKeyboardEvent<SVGGElement>) => {
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault()
      runBoing(ev.currentTarget)
    }
  }

  // ---- real analyse handlers: click or drop hands the file to the upload route
  const openUpload = () => navigate("/upload")

  const dropFile = (file: File) => {
    setPendingResumeFile(file)
    navigate("/upload")
  }

  const handleDragEnter = (ev: ReactDragEvent<HTMLButtonElement>) => {
    ev.preventDefault()
    ev.stopPropagation()
    if (ev.dataTransfer) ev.dataTransfer.dropEffect = "copy"
    setDragOver(true)
  }

  const handleDragOver = (ev: ReactDragEvent<HTMLButtonElement>) => {
    ev.preventDefault()
    ev.stopPropagation()
    if (ev.dataTransfer) ev.dataTransfer.dropEffect = "copy"
    if (!dragOver) setDragOver(true)
  }

  const handleDragLeave = (ev: ReactDragEvent<HTMLButtonElement>) => {
    const next = ev.relatedTarget as Node | null
    if (!next || !ev.currentTarget.contains(next)) setDragOver(false)
  }

  const handleDrop = (ev: ReactDragEvent<HTMLButtonElement>) => {
    ev.preventDefault()
    ev.stopPropagation()
    setDragOver(false)
    const file = ev.dataTransfer?.files?.[0]
    if (file) dropFile(file)
  }

  const dropButton = (
    <button
      type="button"
      className="rsh-drop"
      data-over={dragOver ? "" : undefined}
      onClick={openUpload}
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
    >
      <span className="rsh-drop-lead">Drop your resume here or</span>
      <span className="rsh-drop-cta">
        <SearchIcon />
        Analyse a Resume
      </span>
    </button>
  )

  // ---- wordmark: outlined monoline glyphs built from path primitives, not a font
  const wordLayer = (viewBox: string) => (
    <svg
      className="rsh-word-svg"
      viewBox={viewBox}
      role="group"
      aria-label="ResumAI wordmark and a few playful mascots"
    >
      <defs>
        {glyphs.map((_, i) => (
          <path
            key={i}
            id={glyphId(i)}
            ref={(el) => {
              letterRefs.current[i] = el
            }}
            d={glyphs[i](0)}
          />
        ))}
      </defs>

      {/* The wordmark is a stroked outline: seven raw paths with a uniform stroke weight. */}
      <g
        className="rsh-word-stroke"
        transform={`translate(0 ${WORD_TOP})`}
        style={{ strokeWidth: T }}
        aria-hidden="true"
      >
        {WORD.map((ch, i) => (
          <use key={ch + i} href={`#${glyphId(i)}`} />
        ))}
      </g>

      {/* burst ticks: the bulb bursting above the U and the notes rustling over the M */}
      <g className="rsh-mascot-burst" fill="none" strokeLinecap="round" aria-hidden="true">
        <path d="M644 94l-16-11" />
        <path d="M780 90l16-11" />
        <path d="M1008 78l15-11" />
        <path d="M1012 114l18-7" />
        <path d="M196 66l15-10" />
      </g>

      {/* Mascots sit on top of the wordmark, in front of the letters, never hidden behind them. */}
      <g className="rsh-top-mascots">
        {BOOP_MASCOTS.map((m) => (
          <g key={m.name} transform={`translate(${m.x} ${m.y})`}>
            <g className={`rsh-mascot rsh-mascot--bob rsh-mascot--${m.delay}`}>
              <g
                className="rsh-hit rsh-perch"
                role="button"
                tabIndex={0}
                aria-label={m.label}
                data-cursor="Boop"
                onClick={boing}
                onKeyDown={boingKey}
              >
                <image href={m.src} width={m.w} height={m.h} preserveAspectRatio="xMidYMid meet" />
              </g>
            </g>
          </g>
        ))}
      </g>

      {/* Gerald the coffee mug hangs from the A's right foot in front of the leg and rides its stretch */}
      <g ref={geraldRef} transform={`translate(${GERALD_PIVOT[0]} ${GERALD_PIVOT[1]}) rotate(6.9)`}>
        <g
          className="rsh-hit rsh-poke"
          role="button"
          tabIndex={0}
          aria-label="Poke Gerald, the coffee mug"
          data-cursor="Poke"
          onClick={poke}
          onKeyDown={pokeKey}
        >
          <image href={HERO_MASCOTS.gerald.src} x={-46} y={0} width={92} height={102} preserveAspectRatio="xMidYMid meet" />
        </g>
      </g>
    </svg>
  )

  const cursorLayer = (
    <div ref={cursorRef} className="rsh-cursor" aria-hidden="true">
      <span ref={labelRef} className="rsh-clab" />
    </div>
  )

  if (mobile) {
    return (
      <section
        ref={rootRef}
        className="rsh-hero rsh-hero--mobile"
        data-rsh-pointer=""
        aria-labelledby="rsh-title"
      >
        <div className="rsh-mword" ref={frameRef}>
          <h1 id="rsh-title" className="rsh-sr">
            ResumAI — make your resume work.
          </h1>
          {wordLayer("0 36 1344 720")}
        </div>
        <div className="rsh-mstack">
          <div className="rsh-mcard">
            <ResumeCard lookRef={lookRef} spinRef={spinRef} boxRef={boxRef} />
          </div>
          <div className="rsh-mdrop">{dropButton}</div>
          <ThemedTagline mobile />
        </div>
        {cursorLayer}
      </section>
    )
  }

  return (
    <section
      ref={rootRef}
      className="rsh-hero rsh-hero--stage"
      data-rsh-pointer=""
      aria-labelledby="rsh-title"
      style={{ height: `${HERO_H * k}px` }}
    >
      <div
        ref={frameRef}
        className="rsh-stage"
        style={{
          left: `calc(50% - ${672 * k}px)`,
          top: `${-HERO_TOP * k}px`,
          transform: `scale(${k})`,
        }}
      >
        <div className="rsh-dense" style={{ left: 20, top: 120, width: 90, height: 80 }} aria-hidden="true" />
        <div className="rsh-dense" style={{ left: 1178, top: 120, width: 140, height: 120 }} aria-hidden="true" />
        <div className="rsh-dense" style={{ left: 1000, top: 640, width: 82, height: 70 }} aria-hidden="true" />

        <div className="rsh-word">
          <h1 id="rsh-title" className="rsh-sr">
            ResumAI — make your resume work.
          </h1>
          {wordLayer("0 0 1344 756")}
        </div>

        <svg className="rsh-stars" viewBox="0 0 1344 756" aria-hidden="true" focusable="false">
          {YELLOW_STARS.map(([x, y, s], i) => (
            <Star key={`y${i}`} x={x} y={y} size={s} fill="#ffd65c" delay={-i * 0.7} duration={2.6 + i * 0.35} />
          ))}
          {OUTLINE_STARS.map(([x, y, s], i) => (
            <Star key={`o${i}`} x={x} y={y} size={s} fill="none" stroke="#ffffff" delay={-1.1 - i * 0.9} duration={3.1 + i * 0.4} />
          ))}
          {LAVENDER_STARS.map(([x, y, s], i) => (
            <Star key={`l${i}`} x={x} y={y} size={s} fill="#c9b8ff" delay={-0.5 - i * 0.6} duration={2.9 + i * 0.3} />
          ))}
          {FAINT_STARS.map(([x, y, s], i) => (
            <g key={`f${i}`} opacity={i === 1 ? 0.55 : 0.5}>
              <Star x={x} y={y} size={s} fill="#a9c4ff" delay={-1.6 - i * 0.7} duration={3.6 + i * 0.5} />
            </g>
          ))}
          <Burst cx={612} cy={618} />
          <Burst cx={1302} cy={664} />
        </svg>

        {/* Curved dotted connectors radiate from the 3D resume card to the small feature pills. */}
        <svg className="rsh-links" viewBox="0 0 1344 756" aria-hidden="true" focusable="false">
          {CARD_LINKS.map((l) => (
            <g key={l.id}>
              <path className="rsh-link-dots" d={l.d} style={{ animation: `rsh-dots ${l.dot} linear infinite` }} />
              <path
                className="rsh-link-bead"
                d={l.d}
                pathLength={100}
                style={{ animationDuration: l.dur, animationDelay: l.delay }}
              />
            </g>
          ))}
        </svg>

        <ResumeCard lookRef={lookRef} spinRef={spinRef} boxRef={boxRef} />

        {/* Floating UI: outer box positions, inner wrapper floats, innermost element keeps its rotation. */}
        <div className="rsh-floatabs" style={{ left: 764, top: 334, width: 101, height: 38, animationDelay: "0.34s" }}>
          <div className="rsh-fl" style={{ animationDuration: "3.8s", animationDelay: "-0.6s" }}>
            <div className="rsh-pill rsh-pill--score" style={{ transform: "rotate(6deg)" }}>
              <strong>86% AI Score</strong>
              <span>Resume Score: 86%</span>
            </div>
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 392, top: 410, width: 113, height: 23, animationDelay: "0.38s" }}>
          <div className="rsh-fl" style={{ animationDuration: "4.2s", animationDelay: "-1.7s" }}>
            <div className="rsh-pill rsh-pill--scan" style={{ transform: "rotate(-5deg)" }}>
              AI Resume Scan
            </div>
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 812, top: 460, width: 87, height: 25, animationDelay: "0.42s" }}>
          <div className="rsh-fl" style={{ animationDuration: "3.6s", animationDelay: "-2.3s" }}>
            <div className="rsh-pill rsh-pill--ok" style={{ transform: "rotate(6deg)" }}>
              ✓ 86% Score
            </div>
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 790, top: 578, width: 155, height: 55, animationDelay: "0.46s" }}>
          <div className="rsh-fl" style={{ animationDuration: "4.4s", animationDelay: "-2.8s" }}>
            {dropButton}
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 470, top: 652, width: 85, height: 24, animationDelay: "0.5s" }}>
          <div className="rsh-fl" style={{ animationDuration: "4s", animationDelay: "-1.1s" }}>
            <div className="rsh-pill rsh-pill--optimized" style={{ transform: "rotate(-6deg)" }}>
              <CheckIcon />
              Optimized
            </div>
          </div>
        </div>

        <ThemedTagline />
      </div>
      {cursorLayer}
    </section>
  )
}
