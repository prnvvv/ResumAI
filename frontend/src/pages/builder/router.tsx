import clsx from "clsx"
import { SignOutButton } from "@/components/auth/SignOutButton"
import { handleRoute } from "@/components/landing/nav"
import { SIGNED_IN_PATH } from "@/pages/auth/router"

type BuilderHeaderProps = {
  current?: "dashboard" | "builder"
  authenticated?: boolean
}

export function BuilderHeader({ current, authenticated = false }: BuilderHeaderProps) {
  return (
    <header className="builder-header">
      <div className="builder-container builder-header__inner">
        <a className="builder-brand" href="/" onClick={handleRoute("/")}>
          <span>ResumAI</span>
          <small>Builder</small>
        </a>
        <nav className="builder-nav" aria-label="Resume builder">
          {authenticated ? (
            <a
              className="builder-nav__link"
              href={SIGNED_IN_PATH}
              onClick={handleRoute(SIGNED_IN_PATH)}
            >
              Dashboard
            </a>
          ) : null}
          <a
            className={clsx("builder-nav__link", current === "dashboard" && "is-current")}
            href="/resumes"
            aria-current={current === "dashboard" ? "page" : undefined}
            onClick={handleRoute("/resumes")}
          >
            My resumes
          </a>
          <a
            className="builder-nav__link builder-nav__link--check"
            href="/upload"
            onClick={handleRoute("/upload")}
          >
            Resume check
          </a>
          {authenticated ? (
            <SignOutButton className="builder-nav__link builder-nav__button" />
          ) : null}
        </nav>
      </div>
    </header>
  )
}

export function BuilderFooter() {
  return (
    <footer className="builder-footer">
      <div className="builder-container builder-footer__inner">
        <p>
          ResumAI Resume Builder — structured inputs, preferences and versions. AI generation and
          PDF export arrive in later phases.
        </p>
        <a href="/" onClick={handleRoute("/")}>
          Back to home
        </a>
      </div>
    </footer>
  )
}
