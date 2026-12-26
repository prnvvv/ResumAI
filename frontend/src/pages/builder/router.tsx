import clsx from "clsx"
import { handleRoute } from "@/components/landing/nav"

type BuilderHeaderProps = {
  current?: "dashboard" | "builder"
}

export function BuilderHeader({ current }: BuilderHeaderProps) {
  return (
    <header className="builder-header">
      <div className="builder-container builder-header__inner">
        <a className="builder-brand" href="/" onClick={handleRoute("/")}>
          <span>ResumAI</span>
          <small>Builder</small>
        </a>
        <nav className="builder-nav" aria-label="Resume builder">
          <a
            className={clsx("builder-nav__link", current === "dashboard" && "is-current")}
            href="/resumes"
            aria-current={current === "dashboard" ? "page" : undefined}
            onClick={handleRoute("/resumes")}
          >
            My resumes
          </a>
          <a className="builder-nav__link" href="/upload" onClick={handleRoute("/upload")}>
            Resume check
          </a>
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
