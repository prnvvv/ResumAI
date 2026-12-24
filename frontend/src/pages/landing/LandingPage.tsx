import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react"
import LandingHeader from "@/components/landing/LandingHeader"
import ResumAIHero from "@/components/landing/ResumAIHero"
import { FOOTER_MASCOTS } from "@/components/landing/mascots"
import { handlePlaceholder, handleRoute } from "@/components/landing/nav"
import { THEMES, computeScale, nextTheme } from "@/components/landing/resumai-motion"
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
      <h3 className="rsh-footer-h">{title}</h3>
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
  } as CSSProperties

  return (
    <div className="rsh-page" data-theme={theme.name.toLowerCase()} style={vars}>
      <a className="rsh-skip" href="#rsh-main">
        Skip to main content
      </a>

      <LandingHeader k={k} headerH={headerH} narrow={narrow} theme={theme} onCycleTheme={cycleTheme} />

      <main id="rsh-main" tabIndex={-1}>
        <ResumAIHero k={k} mobile={mobile} say={say} />
      </main>

      <footer className="rsh-footer">
        <div className="rsh-footer-stage">
          <div className="rsh-footer-peek" aria-hidden="true">
            <img
              className="rsh-peek rsh-peek--files"
              src={FOOTER_MASCOTS.peekFiles.src}
              alt=""
              width={108}
              height={108}
              loading="lazy"
              decoding="async"
              draggable={false}
            />
            <img
              className="rsh-peek rsh-peek--pen"
              src={FOOTER_MASCOTS.peekPen.src}
              alt=""
              width={92}
              height={92}
              loading="lazy"
              decoding="async"
              draggable={false}
            />
            <img
              className="rsh-peek rsh-peek--lens"
              src={FOOTER_MASCOTS.peekLens.src}
              alt=""
              width={102}
              height={102}
              loading="lazy"
              decoding="async"
              draggable={false}
            />
          </div>

          <div className="rsh-footer-inner">
            <div className="rsh-footer-lead">
              <h2 className="rsh-footer-title">
                Good work deserves a resume that <span>shows it.</span>
              </h2>
              <p className="rsh-footer-tag">
                Honest ATS and clarity feedback, with fixes built only from what you've actually done.
              </p>
              <div className="rsh-footer-actions">
                <a
                  href={AUTH_PATHS.signup}
                  className="rsh-footer-cta"
                  onClick={handleRoute(AUTH_PATHS.signup)}
                >
                  Get started — it's free
                </a>
                <a
                  href={AUTH_PATHS.login}
                  className="rsh-footer-signin"
                  onClick={handleRoute(AUTH_PATHS.login)}
                >
                  Sign in
                </a>
              </div>
              <img
                className="rsh-footer-letter"
                src={FOOTER_MASCOTS.letter.src}
                alt=""
                width={116}
                height={116}
                loading="lazy"
                decoding="async"
                draggable={false}
              />
              <img
                className="rsh-footer-star"
                src={FOOTER_MASCOTS.star.src}
                alt=""
                width={66}
                height={66}
                loading="lazy"
                decoding="async"
                draggable={false}
              />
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
              <p className="rsh-footer-copy">© 2026 ResumAI</p>
              <p className="rsh-footer-note">Built for the work you've already done.</p>
            </div>
          </div>

          <img
            className="rsh-footer-suitcase"
            src={FOOTER_MASCOTS.suitcase.src}
            alt=""
            width={104}
            height={104}
            loading="lazy"
            decoding="async"
            draggable={false}
          />
        </div>
      </footer>

      <div className="rsh-toast" data-on={toast.on ? "" : undefined} role="status" aria-live="polite">
        {toast.text}
      </div>
    </div>
  )
}
