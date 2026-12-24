import { handleRoute } from "./nav"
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
  const controls = (
    <>
      <button
        type="button"
        className="rsh-flower"
        data-cursor={`Theme: ${theme.name}`}
        aria-label={`Change colours (now ${theme.name})`}
        onClick={onCycleTheme}
      >
        <FlowerIcon />
      </button>
      <a href={AUTH_PATHS.login} className="rsh-hlink rsh-signin" data-magnet="" onClick={handleRoute(AUTH_PATHS.login)}>
        Sign in
      </a>
      <a href={AUTH_PATHS.signup} className="rsh-getstarted" data-magnet="" onClick={handleRoute(AUTH_PATHS.signup)}>
        Get started
        <span className="rsh-free" aria-hidden="true">
          Free
        </span>
      </a>
    </>
  )

  return (
    <header
      className={"rsh-header" + (narrow ? " rsh-header--narrow" : "")}
      data-rsh-pointer=""
      style={{ height: headerH }}
    >
      {narrow ? (
        <div className="rsh-nbar">{controls}</div>
      ) : (
        <div className="rsh-hframe" style={{ transform: `translate(-50%, -50%) scale(${k})` }}>
          <div className="rsh-hactions">{controls}</div>
        </div>
      )}
    </header>
  )
}
