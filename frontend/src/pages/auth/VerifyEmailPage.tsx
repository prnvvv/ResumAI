import { useEffect, useState } from "react"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthLayout } from "@/components/auth/AuthLayout"
import { AuthLink } from "@/components/auth/AuthLink"
import { resendVerificationEmail } from "@/lib/supabase/auth"
import { useAuthSession } from "@/lib/supabase/useAuthSession"
import { AUTH_PATHS, SIGNED_IN_PATH, navigate, useAuthLocation } from "./router"

export function VerifyEmailPage() {
  const location = useAuthLocation()
  const params = new URLSearchParams(location.search)
  const email = params.get("email")?.trim() ?? ""
  const justConfirmed = params.get("confirmed") === "1"
  const { session, user, loading } = useAuthSession()
  const [submitting, setSubmitting] = useState(false)
  const [resendError, setResendError] = useState<string | null>(null)
  const [resent, setResent] = useState(false)

  useEffect(() => {
    if (!loading && session && user) navigate(SIGNED_IN_PATH, { replace: true })
  }, [loading, session, user])

  const handleResend = async () => {
    if (!email) return
    setSubmitting(true)
    setResendError(null)
    const result = await resendVerificationEmail(email)
    setSubmitting(false)
    if (!result.ok) {
      setResendError(result.message)
      return
    }
    setResent(true)
  }

  if (loading) {
    return (
      <AuthLayout
        eyebrow="Email verification"
        title="Checking your email link"
        description="One moment while we confirm your address."
      >
        <div className="auth-loading" role="status" aria-live="polite">
          <span className="auth-spinner auth-spinner--dark" aria-hidden="true" />
          <span>Verifying…</span>
        </div>
      </AuthLayout>
    )
  }

  if (session && user) {
    return (
      <AuthLayout
        eyebrow="Email verified"
        title="You're all set"
        description="Your email address is confirmed. Taking you to your dashboard."
      >
        <div className="auth-loading" role="status" aria-live="polite">
          <span className="auth-spinner auth-spinner--dark" aria-hidden="true" />
          <span>Redirecting to your dashboard…</span>
        </div>
      </AuthLayout>
    )
  }

  if (justConfirmed) {
    return (
      <AuthLayout
        eyebrow="Email verified"
        title="Email confirmed"
        description="Your address is confirmed. Sign in to open your workspace."
      >
        <div className="auth-form">
          <AuthAlert variant="success">
            Your email is confirmed. You can sign in now.
          </AuthAlert>
          <AuthLink className="auth-button auth-button--primary" to={AUTH_PATHS.login}>
            Sign in
          </AuthLink>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      eyebrow="Email verification"
      title="Check your inbox"
      description="One quick step to activate your account."
    >
      <div className="auth-form">
        <div className="auth-mail-illustration" aria-hidden="true">
          <svg viewBox="0 0 160 120" width="160" height="120" fill="none">
            <rect x="18" y="30" width="124" height="76" rx="14" fill="#fff6cf" stroke="#0d137a" strokeWidth="3" />
            <path
              d="M22 40l54 38a8 8 0 0 0 9 0l53-38"
              stroke="#0d137a"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
            <circle cx="132" cy="30" r="16" fill="#2731e8" stroke="#0d137a" strokeWidth="3" />
            <path
              d="m125 30 5 5 9-10"
              stroke="#ffe98a"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </div>

        <AuthAlert variant="info">
          <p>
            {email ? (
              <>
                We sent a verification link to <strong>{email}</strong>.
              </>
            ) : (
              "We sent a verification link to your email address."
            )}
          </p>
          <p className="auth-alert__detail">
            Open the email and click the link to verify your address. Check your spam folder if it
            doesn't arrive within a few minutes.
          </p>
        </AuthAlert>

        {resendError ? <AuthAlert variant="error">{resendError}</AuthAlert> : null}
        {resent ? (
          <AuthAlert variant="success">
            Verification email sent again. The previous link still works until it expires.
          </AuthAlert>
        ) : null}

        <div className="auth-actions">
          {email ? (
            <button
              type="button"
              className="auth-button auth-button--secondary"
              onClick={handleResend}
              disabled={submitting}
              aria-busy={submitting}
            >
              {submitting ? <span className="auth-spinner auth-spinner--dark" aria-hidden="true" /> : null}
              <span>{submitting ? "Sending…" : "Resend verification email"}</span>
            </button>
          ) : null}
          <AuthLink className="auth-button auth-button--primary" to={AUTH_PATHS.login}>
            Back to sign in
          </AuthLink>
        </div>
      </div>
    </AuthLayout>
  )
}
