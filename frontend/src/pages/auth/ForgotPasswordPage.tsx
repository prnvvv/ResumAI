import { useState, type FormEvent } from "react"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthField } from "@/components/auth/AuthField"
import { AuthLayout } from "@/components/auth/AuthLayout"
import { AuthLink } from "@/components/auth/AuthLink"
import { AuthSubmitButton } from "@/components/auth/AuthSubmitButton"
import { sendPasswordResetEmail } from "@/lib/supabase/auth"
import { validateEmail } from "@/lib/supabase/validation"
import { AUTH_PATHS } from "./router"

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("")
  const [fieldError, setFieldError] = useState<string | undefined>()
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [sentTo, setSentTo] = useState<string | null>(null)

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    const emailError = validateEmail(email)
    setFieldError(emailError)
    if (emailError) return

    setSubmitting(true)
    const result = await sendPasswordResetEmail(email)
    setSubmitting(false)
    if (!result.ok) {
      setFormError(result.message)
      return
    }
    setSentTo(email.trim().toLowerCase())
  }

  return (
    <AuthLayout
      eyebrow="Password help"
      title={sentTo ? "Check your inbox" : "Forgot your password?"}
      description={
        sentTo
          ? "We've sent the next step to your email."
          : "Enter your account email and we'll send you a link to choose a new password."
      }
    >
      {sentTo ? (
        <div className="auth-form">
          <AuthAlert variant="success">
            <p>
              If an account exists for <strong>{sentTo}</strong>, a password reset link is on its
              way.
            </p>
            <p className="auth-alert__detail">
              Open the email and follow the link to set a new password. It can take a minute to
              arrive — check your spam folder if you don't see it.
            </p>
          </AuthAlert>

          <div className="auth-actions">
            <AuthLink className="auth-button auth-button--primary" to={AUTH_PATHS.login}>
              Back to sign in
            </AuthLink>
            <button
              type="button"
              className="auth-button auth-button--secondary"
              onClick={() => {
                setSentTo(null)
                setEmail("")
              }}
            >
              Use a different email
            </button>
          </div>
        </div>
      ) : (
        <>
          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            {formError ? <AuthAlert variant="error">{formError}</AuthAlert> : null}

            <AuthField
              id="forgot-email"
              label="Email address"
              type="email"
              value={email}
              onChange={(value) => {
                setEmail(value)
                if (fieldError) setFieldError(undefined)
              }}
              error={fieldError}
              placeholder="you@example.com"
              autoComplete="email"
              inputMode="email"
              spellCheck={false}
              required
              disabled={submitting}
            />

            <AuthSubmitButton loading={submitting} loadingText="Sending reset link…">
              Send reset link
            </AuthSubmitButton>
          </form>

          <p className="auth-card__switch">
            Remembered it? <AuthLink to={AUTH_PATHS.login}>Back to sign in</AuthLink>
          </p>
        </>
      )}
    </AuthLayout>
  )
}
