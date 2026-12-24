import { useState } from "react"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthLink } from "@/components/auth/AuthLink"
import { signOut } from "@/lib/supabase/auth"

type SignedInPanelProps = {
  message: string
  email?: string | null
}

export function SignedInPanel({ message, email }: SignedInPanelProps) {
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleSignOut = async () => {
    setSubmitting(true)
    setError(null)
    const result = await signOut()
    if (!result.ok) setError(result.message)
    setSubmitting(false)
  }

  return (
    <div className="auth-session-panel">
      <AuthAlert variant="success">
        <p>{message}</p>
        {email ? <p className="auth-alert__detail">Signed in as {email}</p> : null}
      </AuthAlert>

      {error ? <AuthAlert variant="error">{error}</AuthAlert> : null}

      <div className="auth-actions">
        <button
          type="button"
          className="auth-button auth-button--primary"
          onClick={handleSignOut}
          disabled={submitting}
          aria-busy={submitting}
        >
          {submitting ? <span className="auth-spinner" aria-hidden="true" /> : null}
          <span>{submitting ? "Signing out…" : "Sign out"}</span>
        </button>
        <a className="auth-button auth-button--secondary" href="/">
          Back to home
        </a>
      </div>

      <p className="auth-card__footnote">
        Your workspace will open from here once the dashboard is connected.{" "}
        <AuthLink to="/auth/login">Return to sign in</AuthLink>
      </p>
    </div>
  )
}
