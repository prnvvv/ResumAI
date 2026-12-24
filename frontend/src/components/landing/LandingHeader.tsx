import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type MouseEvent as ReactMouseEvent,
} from "react"
import Logo from "./Logo"
import { handlePlaceholder, handleRoute } from "./nav"
import type { Theme } from "./resumai-motion"
import { AUTH_PATHS } from "@/pages/auth/router"

// Interactions adapted from Bunkum Wordmark Hero by @kedhareswer.

type LandingHeaderProps = {
  k: number
  headerH: number
  narrow: boolean
  theme: Theme
  onCycleTheme: () => void
}

const NAV_LINKS: { label: string; left: number }[] = [
  { label: "Features", left: 461 },
  { label: "Templates", left: 539 },
  { label: "Pricing", left: 626 },
  { label: "About", left: 693 },
]

/** Rolling label: each character slides up and is replaced from below by its own text-shadow. */
function Roll({ text }: { text: string }) {
  return (
    <>
      <span className="rsh-roll" aria-hidden="true" style={{ "--n": text.length } as CSSProperties}>
        {text.split("").map((ch, i) => (
          <span key={i} style={{ "--i": i } as CSSProperties}>
            {ch === " " ? "\u00a0" : ch}
          </span>
        ))}
      </span>
      <span className="rsh-sr">{text}</span>
    </>
  )
}

function FlowerIcon() {
  return (
    <svg viewBox="0 0 30 30" aria-hidden="true" focusable="false">
      {[0, 1, 2, 3, 4, 5].map((n) => (
        <ellipse
          key={n}
          cx="15"
          cy="8.6"
          rx="3.6"
          ry="6"
          fill="currentColor"
          transform={`rotate(${n * 60} 15 15)`}
          opacity={n % 2 ? 0.55 : 1}
        />
      ))}
      <circle cx="15" cy="15" r="3.4" fill="var(--butter)" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  )
}

export default function LandingHeader({ k, headerH, narrow, theme, onCycleTheme }: LandingHeaderProps) {
  const [open, setOpen] = useState(false)
  const [wasNarrow, setWasNarrow] = useState(narrow)
  const headerRef = useRef<HTMLElement | null>(null)
  const menuBtnRef = useRef<HTMLButtonElement | null>(null)

  // Reset the disclosure if the layout crosses back to desktop.
  if (wasNarrow !== narrow) {
    setWasNarrow(narrow)
    if (!narrow && open) setOpen(false)
  }

  useEffect(() => {
    if (!open || !narrow) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false)
        menuBtnRef.current?.focus()
      }
    }
    const onPointerDown = (event: PointerEvent) => {
      const target = event.target as Node | null
      if (target && headerRef.current && !headerRef.current.contains(target)) setOpen(false)
    }
    document.addEventListener("keydown", onKey)
    document.addEventListener("pointerdown", onPointerDown)
    return () => {
      document.removeEventListener("keydown", onKey)
      document.removeEventListener("pointerdown", onPointerDown)
    }
  }, [open, narrow])

  const flower = (extraClass = "") => (
    <button
      type="button"
      className={"rsh-flower" + (extraClass ? " " + extraClass : "")}
      data-cursor={`Theme: ${theme.name}`}
      aria-label={`Change colours (now ${theme.name})`}
      onClick={onCycleTheme}
    >
      <FlowerIcon />
    </button>
  )

  if (narrow) {
    const closeThen = (action: (event: ReactMouseEvent<HTMLAnchorElement>) => void) => (event: ReactMouseEvent<HTMLAnchorElement>) => {
      setOpen(false)
      action(event)
    }
    const closePlaceholder = (event: ReactMouseEvent<HTMLAnchorElement>) => {
      setOpen(false)
      handlePlaceholder(event)
    }

    return (
      <header
        ref={headerRef}
        className="rsh-header rsh-header--narrow"
        data-rsh-pointer=""
        style={{ height: headerH }}
      >
        <div className="rsh-nbar">
          <a href="/" className="rsh-nlogo" aria-label="ResumAI home" onClick={closeThen(handleRoute("/"))}>
            <Logo size={20} cutoutColor="var(--blue)" />
            <span>ResumAI</span>
          </a>
          <div className="rsh-nright">
            {flower("rsh-flower--n")}
            <a
              href={AUTH_PATHS.signup}
              className="rsh-nget"
              onClick={closeThen(handleRoute(AUTH_PATHS.signup))}
            >
              Get started
              <span className="rsh-free" aria-hidden="true">
                Free
              </span>
            </a>
            <button
              ref={menuBtnRef}
              type="button"
              className="rsh-menubtn"
              aria-label={open ? "Close menu" : "Open menu"}
              aria-expanded={open}
              aria-controls="rsh-mobile-menu"
              onClick={() => setOpen((value) => !value)}
            >
              <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" focusable="false">
                {open ? (
                  <path d="M4.5 4.5 15.5 15.5M15.5 4.5 4.5 15.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                ) : (
                  <path d="M3.5 6H16.5M3.5 10H16.5M3.5 14H16.5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
                )}
              </svg>
            </button>
          </div>
        </div>

        {open && (
          <div id="rsh-mobile-menu" className="rsh-mpanel">
            <nav aria-label="Mobile navigation">
              {NAV_LINKS.map((link) => (
                <a key={link.label} href="#" className="rsh-mlink" onClick={closePlaceholder}>
                  {link.label}
                </a>
              ))}
              <a
                href="/upload"
                className="rsh-mlink rsh-mlink--cta"
                onClick={closeThen(handleRoute("/upload"))}
              >
                Analyse a resume
              </a>
              <a
                href={AUTH_PATHS.login}
                className="rsh-mlink"
                onClick={closeThen(handleRoute(AUTH_PATHS.login))}
              >
                Sign in
              </a>
            </nav>
          </div>
        )}
      </header>
    )
  }

  return (
    <header className="rsh-header" data-rsh-pointer="" style={{ height: headerH }}>
      <div
        className="rsh-hframe"
        style={{ transform: `translate(-50%, -50%) scale(${k})` }}
      >
        <a href="/" className="rsh-logo" data-magnet="" aria-label="ResumAI home" onClick={handleRoute("/")}>
          <Logo size={22} cutoutColor="var(--blue)" />
          <span>ResumAI</span>
        </a>

        {NAV_LINKS.map((link) => (
          <a
            key={link.label}
            href="#"
            className="rsh-hlink"
            style={{ left: link.left }}
            data-magnet=""
            onClick={handlePlaceholder}
          >
            <Roll text={link.label} />
          </a>
        ))}

        {flower()}

        <a href="/upload" className="rsh-analyse" data-magnet="" onClick={handleRoute("/upload")}>
          Analyse a resume
        </a>

        <a
          href={AUTH_PATHS.login}
          className="rsh-hlink rsh-signin"
          style={{ left: 1074 }}
          data-magnet=""
          onClick={handleRoute(AUTH_PATHS.login)}
        >
          <Roll text="Sign in" />
        </a>

        <a
          href={AUTH_PATHS.signup}
          className="rsh-getstarted"
          data-magnet=""
          onClick={handleRoute(AUTH_PATHS.signup)}
        >
          Get started
          <span className="rsh-free" aria-hidden="true">
            Free
          </span>
        </a>
      </div>
    </header>
  )
}
