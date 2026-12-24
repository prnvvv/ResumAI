import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react"
import LandingHeader from "@/components/landing/LandingHeader"
import Logo from "@/components/landing/Logo"
import MascotMarquee from "@/components/landing/MascotMarquee"
import ResumAIHero from "@/components/landing/ResumAIHero"
import { handlePlaceholder, handleRoute } from "@/components/landing/nav"
import { THEMES, computeScale, extrusionFor, nextTheme } from "@/components/landing/resumai-motion"
import { AUTH_PATHS } from "@/pages/auth/router"
import "@/styles/landing/resumai-hero.css"
import "@/styles/landing/landing.css"

// Landing page design adapted from Bunkum Wordmark Hero by @kedhareswer.

function readViewport() {
  return { w: window.innerWidth, h: window.innerHeight }
}

function FooterCol({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  return (
    <div className="rsh-footer-col">
      <h2 className="rsh-footer-h">{title}</h2>
      <ul className="rsh-footer-list">{children}</ul>
    </div>
  )
}

export default function LandingPage() {
  const [viewport, setViewport] = useState(readViewport)
  const [themeIndex, setThemeIndex] = useState(0)
  const [toast, setToast] = useState({ text: "", on: false })
  const toastTimer = useRef(0)

  useEffect(() => {
    const onResize = () => setViewport(readViewport())
    window.addEventListener("resize", onResize)
    return () => window.removeEventListener("resize", onResize)
  }, [])

  useEffect(() => {
    document.title = "ResumAI — Make your resume work."
  }, [])

  useEffect(() => () => window.clearTimeout(toastTimer.current), [])

  const { k, headerH, mobile, narrow } = computeScale(viewport.w, viewport.h)
  const theme = THEMES[themeIndex] ?? THEMES[0]

  const say = useCallback((text: string) => {
    setToast({ text, on: true })
    window.clearTimeout(toastTimer.current)
    toastTimer.current = window.setTimeout(() => setToast((current) => ({ ...current, on: false })), 2800)
  }, [])

  const cycleTheme = useCallback(() => {
    const next = nextTheme(themeIndex)
    setThemeIndex(next)
    say(`${THEMES[next].name}.`)
  }, [themeIndex, say])

  const vars = {
    "--blue": theme.bg,
    "--butter": theme.fg,
    "--deep": theme.deep,
    "--extrude": extrusionFor(theme),
  } as CSSProperties

  return (
    <div className="rsh-page" data-theme={theme.name.toLowerCase()} style={vars}>
      <a className="rsh-skip" href="#rsh-main">
        Skip to main content
      </a>

      <LandingHeader k={k} headerH={headerH} narrow={narrow} theme={theme} onCycleTheme={cycleTheme} />

      <main id="rsh-main" tabIndex={-1}>
        <ResumAIHero k={k} mobile={mobile} say={say} />
        <MascotMarquee />
      </main>

      <footer className="rsh-footer">
        <div className="rsh-footer-inner">
          <div className="rsh-footer-brand">
            <a href="/" className="rsh-footer-logo" aria-label="ResumAI home" onClick={handleRoute("/")}>
              <Logo size={22} cutoutColor="#14307f" />
              <span>ResumAI</span>
            </a>
            <p className="rsh-footer-tag">Make your resume work.</p>
          </div>

          <div className="rsh-footer-cols">
            <FooterCol title="Product">
              <li>
                <a href="#" onClick={handlePlaceholder}>
                  Features
                </a>
              </li>
              <li>
                <a href="#" onClick={handlePlaceholder}>
                  Templates
                </a>
              </li>
              <li>
                <a href="#" onClick={handlePlaceholder}>
                  Pricing
                </a>
              </li>
            </FooterCol>
            <FooterCol title="Company">
              <li>
                <a href="#" onClick={handlePlaceholder}>
                  About
                </a>
              </li>
            </FooterCol>
            <FooterCol title="Account">
              <li>
                <a href={AUTH_PATHS.login} onClick={handleRoute(AUTH_PATHS.login)}>
                  Sign in
                </a>
              </li>
              <li>
                <a href={AUTH_PATHS.signup} onClick={handleRoute(AUTH_PATHS.signup)}>
                  Get started
                </a>
              </li>
            </FooterCol>
          </div>
        </div>
        <div className="rsh-footer-bottom">
          <div className="rsh-footer-bottom-inner">
            <p>© 2026 ResumAI</p>
          </div>
        </div>
      </footer>

      <div className="rsh-toast" data-on={toast.on ? "" : undefined} role="status" aria-live="polite">
        {toast.text}
      </div>
    </div>
  )
}
