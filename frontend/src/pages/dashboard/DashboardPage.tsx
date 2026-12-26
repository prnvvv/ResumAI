import { useEffect, type ReactNode } from "react"
import "@/styles/dashboard/dashboard.css"
import { handleRoute } from "@/components/landing/nav"
import { SignOutButton } from "@/components/auth/SignOutButton"
import { useAuthSession } from "@/lib/supabase/useAuthSession"
import { AUTH_PATHS, SIGNED_IN_PATH } from "@/pages/auth/router"

function ScannerIcon() {
  return (
    <svg viewBox="0 0 32 32" width="30" height="30" fill="none" aria-hidden="true" focusable="false">
      <path
        d="M7 11V8a3 3 0 0 1 3-3h3M22 8a3 3 0 0 1 3 3v3M25 21v3a3 3 0 0 1-3 3h-3M10 27a3 3 0 0 1-3-3v-3"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
      />
      <path d="M6 16h20" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
      <path
        d="m12 11 2.6 3 3-4.5 2.8 8 2.2-2.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

function BuilderIcon() {
  return (
    <svg viewBox="0 0 32 32" width="30" height="30" fill="none" aria-hidden="true" focusable="false">
      <rect x="7" y="5" width="18" height="22" rx="3" stroke="currentColor" strokeWidth="2.2" />
      <path d="M11 11h10M11 16h10M11 21h6" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
      <path d="M23 20v7M19.5 23.5h7" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  )
}

function ArrowIcon() {
  return (
    <svg viewBox="0 0 20 20" width="18" height="18" fill="none" aria-hidden="true" focusable="false">
      <path
        d="M4 10h11M11 5.5 15.5 10 11 14.5"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

type Feature = {
  key: "scanner" | "builder"
  title: string
  description: string
  points: string[]
  action: string
  href: string
  icon: ReactNode
}

const FEATURES: Feature[] = [
  {
    key: "scanner",
    title: "ATS Resume Scanner",
    description:
      "Upload a resume, add a target job description if you have one, and see how well it reads before you apply.",
    points: [
      "Upload PDF or DOCX resumes",
      "Check structure, keywords and job match",
      "Get clear, actionable recommendations",
    ],
    action: "Open ATS Scanner",
    href: "/upload",
    icon: <ScannerIcon />,
  },
  {
    key: "builder",
    title: "Resume Builder",
    description:
      "Collect your experience and preferences in structured sections, then keep tailored versions organised.",
    points: [
      "Capture profile, education and experience",
      "Autosave every edit as you go",
      "Keep version history and restore anytime",
    ],
    action: "Open Resume Builder",
    href: "/resumes",
    icon: <BuilderIcon />,
  },
]

function readDisplayName(user: {
  email?: string | null
  user_metadata?: unknown
}): string | null {
  const metadata = user.user_metadata
  if (metadata && typeof metadata === "object" && "full_name" in metadata) {
    const fullName = (metadata as { full_name?: unknown }).full_name
    if (typeof fullName === "string" && fullName.trim()) return fullName.trim()
  }
  const email = user.email?.trim()
  if (!email) return null
  const local = email.split("@")[0]
  return local ? local : null
}

function initialsFor(name: string | null, email: string | null): string {
  const source = name ?? email?.split("@")[0] ?? ""
  const parts = source.split(/[\s._-]+/).filter(Boolean)
  if (parts.length === 0) return "RA"
  return parts
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("")
}

function DashboardHeader({ email }: { email?: string | null }) {
  return (
    <header className="dashboard-header">
      <div className="dashboard-container dashboard-header__inner">
        <a
          className="dashboard-brand"
          href={SIGNED_IN_PATH}
          onClick={handleRoute(SIGNED_IN_PATH)}
        >
          <span>ResumAI</span>
          <small>Dashboard</small>
        </a>
        {email ? (
          <nav className="dashboard-nav" aria-label="Account">
            <span className="dashboard-nav__email" title={email}>
              {email}
            </span>
            <SignOutButton className="dashboard-nav__signout" />
          </nav>
        ) : null}
      </div>
    </header>
  )
}

function DashboardFooter() {
  return (
    <footer className="dashboard-footer">
      <div className="dashboard-container dashboard-footer__inner">
        <p>ResumAI — resume intelligence and a structured builder in one workspace.</p>
        <a href="/" onClick={handleRoute("/")}>
          Back to home
        </a>
      </div>
    </footer>
  )
}

function StateFrame({ children }: { children: ReactNode }) {
  return (
    <div className="dashboard-page dashboard-page--centered">
      <a className="dashboard-skip" href="#dashboard-main">
        Skip to dashboard
      </a>
      <DashboardHeader />
      <main className="dashboard-main dashboard-main--centered" id="dashboard-main">
        <div className="dashboard-container">{children}</div>
      </main>
      <DashboardFooter />
    </div>
  )
}

export default function DashboardPage() {
  const { session, user, loading } = useAuthSession()

  useEffect(() => {
    document.title = "Dashboard · ResumAI"
  }, [])

  if (loading) {
    return (
      <StateFrame>
        <section className="dashboard-gate" role="status" aria-live="polite">
          <p className="dashboard-gate__kicker">Dashboard</p>
          <h1 className="dashboard-gate__title">Checking your session…</h1>
          <p className="dashboard-gate__text">Loading your private workspace.</p>
        </section>
      </StateFrame>
    )
  }

  if (!session || !user) {
    return (
      <StateFrame>
        <section className="dashboard-gate" aria-labelledby="dashboard-gate-title">
          <p className="dashboard-gate__kicker">Dashboard</p>
          <h1 id="dashboard-gate-title" className="dashboard-gate__title">
            Sign in to open your dashboard
          </h1>
          <p className="dashboard-gate__text">
            Your profile, resume scanner results and resume builder versions live privately under
            your account. Guest resume scanning stays available without signing in.
          </p>
          <div className="dashboard-gate__actions">
            <a
              className="dashboard-button dashboard-button--primary"
              href={AUTH_PATHS.login}
              onClick={handleRoute(AUTH_PATHS.login)}
            >
              Sign in
            </a>
            <a
              className="dashboard-button dashboard-button--secondary"
              href={AUTH_PATHS.signup}
              onClick={handleRoute(AUTH_PATHS.signup)}
            >
              Create account
            </a>
          </div>
        </section>
      </StateFrame>
    )
  }

  const displayName = readDisplayName(user)
  const email = user.email ?? null
  const initials = initialsFor(displayName, email)

  return (
    <div className="dashboard-page">
      <a className="dashboard-skip" href="#dashboard-main">
        Skip to dashboard
      </a>
      <DashboardHeader email={email} />

      <main className="dashboard-main" id="dashboard-main">
        <div className="dashboard-container">
          <section className="dashboard-hero" aria-labelledby="dashboard-title">
            <p className="dashboard-hero__kicker">Your workspace</p>
            <h1 id="dashboard-title" className="dashboard-hero__title">
              {displayName ? `Welcome back, ${displayName}.` : "Welcome back."}
            </h1>
            <p className="dashboard-hero__text">
              Pick a tool to get moving. Scan an existing resume for ATS feedback, or open the
              builder to shape a structured resume from your own details.
            </p>
          </section>

          <div className="dashboard-layout">
            <section className="dashboard-profile" aria-labelledby="profile-heading">
              <h2 id="profile-heading" className="dashboard-profile__heading">
                Profile
              </h2>
              <div className="dashboard-profile__identity">
                <span className="dashboard-profile__avatar" aria-hidden="true">
                  {initials}
                </span>
                <div>
                  <p className="dashboard-profile__name">{displayName ?? "ResumAI member"}</p>
                  <p className="dashboard-profile__email">{email ?? "No email on file"}</p>
                </div>
              </div>
              <dl className="dashboard-profile__details">
                <div>
                  <dt>Account</dt>
                  <dd>Active</dd>
                </div>
                <div>
                  <dt>Workspace</dt>
                  <dd>Personal</dd>
                </div>
                <div>
                  <dt>Tools</dt>
                  <dd>Scanner, Builder</dd>
                </div>
              </dl>
              <p className="dashboard-profile__note">
                Profile editing and saved preferences are coming in a later update.
              </p>
            </section>

            <section className="dashboard-features" aria-labelledby="features-heading">
              <header className="dashboard-features__header">
                <p className="dashboard-features__kicker">Choose a tool</p>
                <h2 id="features-heading" className="dashboard-features__heading">
                  Where do you want to start?
                </h2>
              </header>

              <div className="dashboard-feature-grid">
                {FEATURES.map((feature) => (
                  <article
                    key={feature.key}
                    className={`dashboard-feature dashboard-feature--${feature.key}`}
                    aria-labelledby={`feature-${feature.key}-title`}
                  >
                    <span className="dashboard-feature__icon" aria-hidden="true">
                      {feature.icon}
                    </span>
                    <h3 id={`feature-${feature.key}-title`} className="dashboard-feature__title">
                      {feature.title}
                    </h3>
                    <p className="dashboard-feature__text">{feature.description}</p>
                    <ul className="dashboard-feature__list">
                      {feature.points.map((point) => (
                        <li key={point}>{point}</li>
                      ))}
                    </ul>
                    <a
                      className="dashboard-button dashboard-button--primary dashboard-feature__action"
                      href={feature.href}
                      onClick={handleRoute(feature.href)}
                    >
                      <span>{feature.action}</span>
                      <ArrowIcon />
                    </a>
                  </article>
                ))}
              </div>
            </section>
          </div>
        </div>
      </main>

      <DashboardFooter />
    </div>
  )
}
