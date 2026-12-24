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
  DESIGN_W,
  SPIN,
  TAU_LETTER,
  TAU_LOOK,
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
  [197, 166, 22],
  [184, 182, 12],
  [474, 491, 18],
  [486, 505, 11],
  [1204, 628, 15],
]
const OUTLINE_STARS: readonly (readonly [number, number, number])[] = [
  [404, 353, 17],
  [1222, 613, 15],
]
const LAVENDER_STARS: readonly (readonly [number, number, number])[] = [
  [724, 293, 17],
  [734, 305, 10],
]
const FAINT_STARS: readonly (readonly [number, number, number])[] = [
  [895, 489, 12],
  [1224, 636, 50],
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
    <p className={"rsh-tagline" + (mobile ? " rsh-tagline--mobile" : "")} style={mobile ? undefined : ({ left: 18, top: 546, width: 340 } as CSSProperties)}>
      <strong>MAKE YOUR RESUME WORK.</strong> — AI-powered resume analysis that gets you hired.
    </p>
  )
}

export default function ResumAIHero({ k, mobile, say }: ResumAIHeroProps) {
  const rootRef = useRef<HTMLElement | null>(null)
  // The box whose width maps 1:1 onto the 1344-unit design space: the scaled stage on desktop, the cropped wordmark on mobile.
  const frameRef = useRef<HTMLDivElement | null>(null)
  const lookRef = useRef<HTMLDivElement | null>(null)
  const spinRef = useRef<HTMLDivElement | null>(null)
  const geraldRef = useRef<SVGGElement | null>(null)
  const faceRefs = useRef<(SVGPathElement | null)[]>([])
  const clipRefs = useRef<(SVGPathElement | null)[]>([])
  const extRefs = useRef<(SVGPathElement | null)[]>([])
  const bevelRefs = useRef<(SVGPathElement | null)[]>([])
  const cursorRef = useRef<HTMLDivElement | null>(null)
  const labelRef = useRef<HTMLSpanElement | null>(null)

  const stRef = useRef<HeroState>(createInitialState())
  const [dragOver, setDragOver] = useState(false)
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "")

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

    // Wordmark: each stem lengthens toward the pointer and eases back.
    stretchTargets(active ? designX : null, st.tg)
    for (let i = 0; i < glyphs.length; i++) {
      st.e[i] = st.still ? st.tg[i] : approach(st.e[i], st.tg[i], dt, TAU_LETTER)
      if (Math.abs(st.e[i] - st.tg[i]) > 0.05) busy = true
      const d = glyphs[i](round1(st.e[i]))
      put(faceRefs.current[i], "d", d)
      put(clipRefs.current[i], "d", d)
      put(extRefs.current[i], "d", d)
      put(bevelRefs.current[i], "d", d)
    }

    // Gerald rides the right leg of the A; he swings when poked and lets go on every fifth poke.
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
    const gy = 586 + round1(st.e[5]) + st.hy + st.fy
    const gr = (st.ga * 180) / Math.PI + st.fr
    put(geraldRef.current, "transform@", `translate(1166 ${round1(gy)}) rotate(${round1(gr)})`)

    // Resume card: turns toward the pointer, idles round on its own.
    if (!st.still) {
      let look = { rx: 0, ry: 0 }
      if (pointing && heroUp && rect.width > 0 && rect.height > 0) {
        look = lookAt(
          (st.px - rect.left - rect.width / 2) / (rect.width / 2),
          (st.py - rect.top - rect.height / 2) / (rect.height / 2),
        )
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

  // Window-level pointer tracking so the header and the stage share the cursor label, magnets and stretch.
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

  // ---- SVG layers
  const clipId = (i: number) => `rsh-clip-${uid}-${i}`

  const wordLayer = (viewBox: string) => (
    <>
      <h1 id="rsh-title" className="rsh-sr">
        ResumAI — make your resume work.
      </h1>
      <svg className="rsh-word-svg" viewBox={viewBox} aria-hidden="true" focusable="false">
        <defs>
          {glyphs.map((_, i) => (
            <clipPath key={i} id={clipId(i)} clipPathUnits="userSpaceOnUse">
              <path
                ref={(el) => {
                  clipRefs.current[i] = el
                }}
                d={glyphs[i](0)}
              />
            </clipPath>
          ))}
        </defs>
        {glyphs.map((glyph, i) => (
          <g key={i}>
            <path
              ref={(el) => {
                extRefs.current[i] = el
              }}
              d={glyph(0)}
              transform="translate(0 8)"
              fill="var(--extrude, #c9ad6b)"
              stroke="#1e3a80"
              strokeWidth={4}
              strokeLinejoin="round"
            />
            <path
              ref={(el) => {
                faceRefs.current[i] = el
              }}
              d={glyph(0)}
              fill="var(--butter)"
              stroke="#1e3a80"
              strokeWidth={3}
              strokeLinejoin="round"
            />
            <path
              ref={(el) => {
                bevelRefs.current[i] = el
              }}
              d={glyph(0)}
              fill="none"
              stroke="#fff"
              strokeOpacity={0.45}
              strokeWidth={10}
              strokeLinejoin="round"
              clipPath={`url(#${clipId(i)})`}
            />
          </g>
        ))}
      </svg>
    </>
  )

  const mascotLayer = (viewBox: string) => (
    <svg className="rsh-mascots" viewBox={viewBox} role="group" aria-label="Playful ResumAI mascots">
      {/* R top: neck_tie.png — walk bob 5px and rock 3deg over 2.8s */}
      <g transform="translate(24 172)">
        <g className="rsh-mascot rsh-mascot--bob rsh-mascot--a">
          <image href={HERO_MASCOTS.topR.src} width={80} height={100} preserveAspectRatio="xMidYMid meet" />
        </g>
      </g>
      {/* beside the S: paper_clip.png — bob */}
      <g transform="translate(362 499)">
        <g className="rsh-mascot rsh-mascot--bob rsh-mascot--b">
          <image href={HERO_MASCOTS.besideS.src} width={95} height={108} preserveAspectRatio="xMidYMid meet" />
        </g>
      </g>
      {/* on the A/I: pink_pages.png — delayed bob */}
      <g transform="translate(1120 390)">
        <g className="rsh-mascot rsh-mascot--bob rsh-mascot--c">
          <image href={HERO_MASCOTS.onAI.src} width={104} height={100} preserveAspectRatio="xMidYMid meet" />
        </g>
      </g>
      {/* under the A's right leg: coffee_mug.png = Gerald. Pivot is the top centre of his box (1166, 586 + e[5]). */}
      <g ref={geraldRef} transform="translate(1166 586) rotate(6.9)">
        <g
          className="rsh-hit"
          role="button"
          tabIndex={0}
          aria-label="Poke Gerald, the coffee mug"
          data-cursor="Poke"
          onClick={poke}
          onKeyDown={pokeKey}
        >
          <image href={HERO_MASCOTS.gerald.src} x={-40} y={0} width={80} height={100} preserveAspectRatio="xMidYMid meet" />
        </g>
      </g>
      {/* in the U: idea_bulb.png — click for a boing */}
      <g transform="translate(647 160)">
        <g
          className="rsh-perch rsh-hit"
          role="button"
          tabIndex={0}
          aria-label="Boop the idea bulb"
          data-cursor="Boop"
          onClick={boing}
          onKeyDown={boingKey}
        >
          <image href={HERO_MASCOTS.inU.src} width={52} height={56} preserveAspectRatio="xMidYMid meet" />
        </g>
      </g>
      {/* in the M's valley: brain.png — still, tilted -8deg */}
      <g transform="translate(866 205)">
        <image
          href={HERO_MASCOTS.inMV.src}
          width={44}
          height={62}
          preserveAspectRatio="xMidYMid meet"
          transform="rotate(-8 22 31)"
        />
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
          {wordLayer("0 150 1344 610")}
          {mascotLayer("0 150 1344 610")}
        </div>
        <div className="rsh-mstack">
          <div className="rsh-mcard">
            <ResumeCard lookRef={lookRef} spinRef={spinRef} />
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
      style={{ height: `${668 * k}px` }}
    >
      <div
        ref={frameRef}
        className="rsh-stage"
        style={{
          left: `calc(50% - ${672 * k}px)`,
          top: `${-88 * k}px`,
          transform: `scale(${k})`,
        }}
      >
        <div className="rsh-dense" style={{ left: 16, top: 464, width: 86, height: 70 }} aria-hidden="true" />
        <div className="rsh-dense" style={{ left: 1178, top: 150, width: 140, height: 152 }} aria-hidden="true" />
        <div className="rsh-dense" style={{ left: 1012, top: 612, width: 73, height: 82 }} aria-hidden="true" />

        <div className="rsh-word">{wordLayer("0 0 1344 756")}</div>
        {mascotLayer("0 0 1344 756")}

        <svg className="rsh-wires" viewBox="0 0 1344 756" aria-hidden="true" focusable="false">
          <g fill="none" stroke="#8b93b8" strokeWidth={1.3} strokeDasharray="5 4" strokeLinecap="round">
            <path d="M515 443Q525 470 555 476" />
            <path d="M784 489Q815 491 826 468" />
            <path d="M781 509Q810 517 814 540" />
          </g>
        </svg>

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
          <Burst cx={890} cy={437} />
          <Burst cx={374} cy={631} />
        </svg>

        <ResumeCard lookRef={lookRef} spinRef={spinRef} />

        {/* Floating UI: outer box positions, inner wrapper floats, innermost element keeps its rotation. */}
        <div className="rsh-floatabs" style={{ left: 717, top: 349, width: 101, height: 38, animationDelay: "0.34s" }}>
          <div className="rsh-fl" style={{ animationDuration: "3.8s", animationDelay: "-0.6s" }}>
            <div className="rsh-pill rsh-pill--score" style={{ transform: "rotate(6deg)" }}>
              <strong>86% AI Score</strong>
              <span>Resume Score: 86%</span>
            </div>
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 442, top: 412, width: 113, height: 23, animationDelay: "0.38s" }}>
          <div className="rsh-fl" style={{ animationDuration: "4.2s", animationDelay: "-1.7s" }}>
            <div className="rsh-pill rsh-pill--scan" style={{ transform: "rotate(-5deg)" }}>
              AI Resume Scan
            </div>
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 798, top: 440, width: 87, height: 25, animationDelay: "0.42s" }}>
          <div className="rsh-fl" style={{ animationDuration: "3.6s", animationDelay: "-2.3s" }}>
            <div className="rsh-pill rsh-pill--ok" style={{ transform: "rotate(6deg)" }}>
              ✓ 86% Score
            </div>
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 754, top: 546, width: 155, height: 55, animationDelay: "0.46s" }}>
          <div className="rsh-fl" style={{ animationDuration: "4.4s", animationDelay: "-2.8s" }}>
            {dropButton}
          </div>
        </div>

        <div className="rsh-floatabs" style={{ left: 491, top: 644, width: 85, height: 24, animationDelay: "0.5s" }}>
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
