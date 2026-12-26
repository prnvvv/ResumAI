import { useEffect, useState, type FormEvent } from "react"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthField } from "@/components/auth/AuthField"
import { AuthLayout } from "@/components/auth/AuthLayout"
import { AuthLink } from "@/components/auth/AuthLink"
import { AuthSubmitButton } from "@/components/auth/AuthSubmitButton"
import { signInWithEmail } from "@/lib/supabase/auth"
import { useAuthSession } from "@/lib/supabase/useAuthSession"
import { validateEmail } from "@/lib/supabase/validation"
import { AUTH_PATHS, SIGNED_IN_PATH, navigate, useAuthLocation } from "./router"

type FieldErrors = {
  email?: string
  password?: string
}

export function LoginPage() {
  const location = useAuthLocation()
  const params = new URLSearchParams(location.search)
  const resetSuccess = params.get("reset") === "success"
  const { session, user, loading: sessionLoading } = useAuthSession()

  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!sessionLoading && session && user) navigate(SIGNED_IN_PATH, { replace: true })
  }, [sessionLoading, session, user])

  const validate = (): FieldErrors => {
    const errors: FieldErrors = {}
    const emailError = validateEmail(email)
    if (emailError) errors.email = emailError
    if (!password) errors.password = "Enter your password."
    return errors
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    const errors = validate()
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    const result = await signInWithEmail(email, password)
    if (!result.ok) {
      setSubmitting(false)
      setFormError(result.message)
      return
    }
    navigate(SIGNED_IN_PATH, { replace: true })
  }

  if (sessionLoading) {
    return (
      <AuthLayout
        eyebrow="Welcome back"
        title="Checking your session"
        description="One moment while we look up your sign-in state."
      >
        <div className="auth-loading" role="status" aria-live="polite">
          <span className="auth-spinner auth-spinner--dark" aria-hidden="true" />
          <span>Checking session…</span>
        </div>
      </AuthLayout>
    )
  }

  if (session && user) {
    return (
      <AuthLayout
        eyebrow="Welcome back"
        title="Opening your dashboard"
        description="Taking you to your workspace."
      >
        <div className="auth-loading" role="status" aria-live="polite">
          <span className="auth-spinner auth-spinner--dark" aria-hidden="true" />
          <span>Redirecting to your dashboard…</span>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      eyebrow="Welcome back"
      title="Sign in to ResumAI"
      description="Pick up where you left off — your analyses and resume versions are waiting."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {resetSuccess ? (
          <AuthAlert variant="success">
            Password updated. Sign in with your new password.
          </AuthAlert>
        ) : null}

        {formError ? <AuthAlert variant="error">{formError}</AuthAlert> : null}

        <AuthField
          id="login-email"
          label="Email address"
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value)
            if (fieldErrors.email) setFieldErrors((current) => ({ ...current, email: undefined }))
          }}
          error={fieldErrors.email}
          placeholder="you@example.com"
          autoComplete="email"
          inputMode="email"
          spellCheck={false}
          required
          disabled={submitting}
        />

        <div className="auth-field-group">
          <AuthField
            id="login-password"
            label="Password"
            type="password"
            value={password}
            onChange={(value) => {
              setPassword(value)
              if (fieldErrors.password) setFieldErrors((current) => ({ ...current, password: undefined }))
            }}
            error={fieldErrors.password}
            placeholder="Enter your password"
            autoComplete="current-password"
            required
            disabled={submitting}
          />
          <AuthLink className="auth-inline-link auth-inline-link--end" to={AUTH_PATHS.forgotPassword}>
            Forgot password?
          </AuthLink>
        </div>

        <AuthSubmitButton loading={submitting} loadingText="Signing in…">
          Sign in
        </AuthSubmitButton>
      </form>

      <p className="auth-card__switch">
        New to ResumAI? <AuthLink to={AUTH_PATHS.signup}>Create an account</AuthLink>
      </p>
    </AuthLayout>
  )
}
