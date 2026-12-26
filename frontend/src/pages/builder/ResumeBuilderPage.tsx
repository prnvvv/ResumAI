import { useEffect, useState, type ReactNode } from "react"
import { handleRoute } from "@/components/landing/nav"
import { BuilderApiError, getResume } from "@/lib/builder/api"
import type { ResumeDataResponse } from "@/lib/builder/types"
import { SpinnerIcon, WarningIcon } from "@/components/builder/icons"
import { BuilderFooter, BuilderHeader } from "./router"
import { BuilderWorkspace } from "./BuilderWorkspace"

type ResumeBuilderPageProps = {
  resumeId: string
  accessToken: string
  userId: string
}

function BuilderStateFrame({ title, children }: { title: string; children: ReactNode }) {
  useEffect(() => {
    document.title = `${title} · ResumAI`
  }, [title])

  return (
    <div className="builder-page builder-page--centered">
      <a className="builder-skip" href="#builder-main">
        Skip to resume builder
      </a>
      <BuilderHeader current="builder" authenticated />
      <main className="builder-main builder-main--centered" id="builder-main">
        <div className="builder-container">{children}</div>
      </main>
      <BuilderFooter />
    </div>
  )
}

export function ResumeBuilderPage({ resumeId, accessToken, userId }: ResumeBuilderPageProps) {
  const [resume, setResume] = useState<ResumeDataResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [notFound, setNotFound] = useState(false)
  const [reloadNonce, setReloadNonce] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getResume(accessToken, resumeId, controller.signal)
      .then((response) => {
        if (controller.signal.aborted) return
        setResume(response)
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return
        setResume(null)
        if (cause instanceof BuilderApiError) {
          if (cause.status === 404) {
            setNotFound(true)
            return
          }
          setError(cause.message)
          return
        }
        setError("Couldn't open this resume. Check your connection and try again.")
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [resumeId, accessToken, reloadNonce])

  const retry = () => {
    setLoading(true)
    setError(null)
    setNotFound(false)
    setReloadNonce((value) => value + 1)
  }

  if (loading) {
    return (
      <BuilderStateFrame title="Opening resume">
        <section className="builder-gate" role="status" aria-live="polite">
          <p className="builder-gate__kicker">Resume Builder</p>
          <h1 className="builder-gate__title">Opening your resume…</h1>
          <p className="builder-gate__text">
            Loading your saved content, preferences and section layout from your private
            workspace.
          </p>
          <p className="builder-loading builder-loading--dark">
            <SpinnerIcon className="builder-icon builder-icon--sm builder-spin" />
            <span>Fetching the latest revision…</span>
          </p>
        </section>
      </BuilderStateFrame>
    )
  }

  if (notFound) {
    return (
      <BuilderStateFrame title="Resume not found">
        <section className="builder-gate" aria-labelledby="builder-notfound-title">
          <p className="builder-gate__kicker">Not found</p>
          <h1 id="builder-notfound-title" className="builder-gate__title">
            We couldn’t find that resume
          </h1>
          <p className="builder-gate__text">
            It may have been permanently deleted, or it belongs to a different account. Only your
            own resumes can be opened in the builder.
          </p>
          <div className="builder-gate__actions">
            <a
              className="builder-button builder-button--primary"
              href="/resumes"
              onClick={handleRoute("/resumes")}
            >
              Back to my resumes
            </a>
          </div>
        </section>
      </BuilderStateFrame>
    )
  }

  if (error || !resume) {
    return (
      <BuilderStateFrame title="Couldn’t open resume">
        <section className="builder-gate" role="alert">
          <p className="builder-gate__kicker">Resume Builder</p>
          <h1 className="builder-gate__title">
            <WarningIcon className="builder-icon" />
            <span>We couldn’t open this resume</span>
          </h1>
          <p className="builder-gate__text">
            {error ?? "Something went wrong while loading the resume. Try again."}
          </p>
          <div className="builder-gate__actions">
            <button
              type="button"
              className="builder-button builder-button--primary"
              onClick={retry}
            >
              Try again
            </button>
            <a
              className="builder-button builder-button--secondary"
              href="/resumes"
              onClick={handleRoute("/resumes")}
            >
              Back to my resumes
            </a>
          </div>
        </section>
      </BuilderStateFrame>
    )
  }

  return (
    <BuilderWorkspace
      key={`${resume.resume_id}:${reloadNonce}`}
      initialResume={resume}
      accessToken={accessToken}
      userId={userId}
      onReloadRequested={retry}
    />
  )
}
