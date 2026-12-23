import type { ReactNode } from "react"
import gerald from "@/assets/bunkum/s1.webp"
import blob from "@/assets/bunkum/s0.webp"
import aubergine from "@/assets/bunkum/s2.webp"
import { isSupabaseConfigured } from "@/lib/supabase/client"

type AuthLayoutProps = {
  eyebrow: string
  title: string
  description: string
  children: ReactNode
}

export function AuthLayout({ eyebrow, title, description, children }: AuthLayoutProps) {
  return (
    <div className="auth-page">
      <a className="auth-skip" href="#auth-main">
        Skip to form
      </a>
      <div className="auth-shell">
        <aside className="auth-brand" aria-label="About ResumAI">
          <a className="auth-brand__pill" href="/">
            <span>ResumAI</span>
            <small>©2026</small>
          </a>

          <div className="auth-brand__copy">
            <p className="auth-brand__kicker">Resume intelligence studio</p>
            <p className="auth-brand__headline">
              Your resume,
              <br />
              ready for the role.
            </p>
            <p className="auth-brand__body">
              Scan, score and tailor your resume against real job descriptions — without inventing
              a single line.
            </p>
          </div>

          <p className="auth-brand__foot">
            Private by design. Your resume and history stay yours.
          </p>
        </aside>

        <main className="auth-panel" id="auth-main">
          <div className="auth-stage">
            <div className="auth-characters" aria-hidden="true">
              <img className="auth-char auth-char--blob" src={blob} alt="" width="277" height="299" />
              <img className="auth-char auth-char--gerald" src={gerald} alt="" width="238" height="299" />
              <img
                className="auth-char auth-char--aubergine"
                src={aubergine}
                alt=""
                width="195"
                height="299"
              />
            </div>

            <div className="auth-card">
              <header className="auth-card__header">
                <p className="auth-card__eyebrow">{eyebrow}</p>
                <h1 className="auth-card__title">{title}</h1>
                <p className="auth-card__description">{description}</p>
              </header>

              {!isSupabaseConfigured() ? (
                <div className="auth-setup-note" role="status">
                  <strong>Authentication is not configured yet.</strong> Add{" "}
                  <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> to{" "}
                  <code>frontend/.env</code>, then restart the dev server.
                </div>
              ) : null}

              {children}
            </div>
          </div>

          <p className="auth-panel__foot">
            <a href="/">Back to landing page</a>
          </p>
        </main>
      </div>
    </div>
  )
}
