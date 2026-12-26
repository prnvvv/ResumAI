import { useEffect, type ReactNode } from "react"
import "@/styles/builder/builder.css"
import { handleRoute } from "@/components/landing/nav"
import { useAuthSession } from "@/lib/supabase/useAuthSession"
import { useAuthLocation } from "@/pages/auth/router"
import { ResumeBuilderPage } from "./ResumeBuilderPage"
import { ResumeDashboardPage } from "./ResumeDashboardPage"
import { BuilderFooter, BuilderHeader } from "./router"
import { parseBuilderPath } from "./routes"

function BuilderShell({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  useEffect(() => {
    document.title = `${title} · ResumAI`
  }, [title])

  return (
    <div className="builder-page builder-page--centered">
      <a className="builder-skip" href="#builder-main">
        Skip to resume builder
      </a>
      <BuilderHeader />
      <main className="builder-main builder-main--centered" id="builder-main">
        <div className="builder-container">{children}</div>
      </main>
      <BuilderFooter />
    </div>
  )
}

export default function BuilderApp() {
  const { pathname } = useAuthLocation()
  const { session, user, loading } = useAuthSession()

  if (loading) {
    return (
      <BuilderShell title="Resume Builder">
        <section className="builder-gate" role="status" aria-live="polite">
          <p className="builder-gate__kicker">Resume Builder</p>
          <h1 className="builder-gate__title">Checking your session…</h1>
          <p className="builder-gate__text">Loading your private workspace.</p>
        </section>
      </BuilderShell>
    )
  }

  if (!session || !user) {
    return (
      <BuilderShell title="Sign in to build a resume">
        <section className="builder-gate" aria-labelledby="builder-gate-title">
          <p className="builder-gate__kicker">Resume Builder</p>
          <h1 id="builder-gate-title" className="builder-gate__title">
            Sign in to build and save resumes
          </h1>
          <p className="builder-gate__text">
            The resume builder stores your preferences, content and version history privately
            under your account. Resume analysis on the upload page stays available without an
            account.
          </p>
          <div className="builder-gate__actions">
            <a
              className="builder-button builder-button--primary"
              href="/auth/login"
              onClick={handleRoute("/auth/login")}
            >
              Sign in
            </a>
            <a
              className="builder-button builder-button--secondary"
              href="/auth/signup"
              onClick={handleRoute("/auth/signup")}
            >
              Create account
            </a>
          </div>
        </section>
      </BuilderShell>
    )
  }

  const route = parseBuilderPath(pathname)

  if (route.kind === "dashboard") {
    return <ResumeDashboardPage accessToken={session.access_token} />
  }

  if (route.kind === "builder") {
    return (
      <ResumeBuilderPage
        key={route.resumeId}
        resumeId={route.resumeId}
        accessToken={session.access_token}
        userId={user.id}
      />
    )
  }

  return (
    <BuilderShell title="Page not found">
      <section className="builder-gate" aria-labelledby="builder-missing-title">
        <p className="builder-gate__kicker">Not found</p>
        <h1 id="builder-missing-title" className="builder-gate__title">
          That builder page doesn’t exist
        </h1>
        <p className="builder-gate__text">
          Check the address, or head back to your resumes to continue where you left off.
        </p>
        <div className="builder-gate__actions">
          <a
            className="builder-button builder-button--primary"
            href="/resumes"
            onClick={handleRoute("/resumes")}
          >
            Go to my resumes
          </a>
        </div>
      </section>
    </BuilderShell>
  )
}
