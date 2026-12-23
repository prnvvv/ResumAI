import { useState, type FormEvent } from "react"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthField } from "@/components/auth/AuthField"
import { AuthLayout } from "@/components/auth/AuthLayout"
import { AuthLink } from "@/components/auth/AuthLink"
import { AuthSubmitButton } from "@/components/auth/AuthSubmitButton"
import { PasswordChecklist } from "@/components/auth/PasswordChecklist"
import { isSupabaseConfigured } from "@/lib/supabase/client"
import { signOut, updatePassword } from "@/lib/supabase/auth"
import { useAuthSession } from "@/lib/supabase/useAuthSession"
import { validatePassword, validatePasswordConfirmation } from "@/lib/supabase/validation"
import { AUTH_PATHS, navigate } from "./router"

export function ResetPasswordPage() {
  const configured = isSupabaseConfigured()
  const { session, loading } = useAuthSession()
  const [password, setPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const [fieldErrors, setFieldErrors] = useState<{ password?: string; confirmPassword?: string }>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    const errors: { password?: string; confirmPassword?: string } = {}
    const passwordError = validatePassword(password)
    if (passwordError) errors.password = passwordError
    const confirmError = validatePasswordConfirmation(password, confirmPassword)
    if (confirmError) errors.confirmPassword = confirmError
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    const result = await updatePassword(password)
    if (!result.ok) {
      setSubmitting(false)
      setFormError(result.message)
      return
    }

    await signOut()
    navigate(`${AUTH_PATHS.login}?reset=success`, { replace: true })
  }

  if (!configured) {
    return (
      <AuthLayout
        eyebrow="Choose a new password"
        title="Reset link unavailable"
        description="Authentication isn't configured on this frontend yet."
      >
        <AuthAlert variant="info">
          Password reset links can only be verified once the Supabase project is connected.
        </AuthAlert>
        <p className="auth-card__switch">
          <AuthLink to={AUTH_PATHS.login}>Back to sign in</AuthLink>
        </p>
      </AuthLayout>
    )
  }

  if (loading) {
    return (
      <AuthLayout
        eyebrow="Choose a new password"
        title="Checking your reset link"
        description="One moment while we verify the link from your email."
      >
        <div className="auth-loading" role="status" aria-live="polite">
          <span className="auth-spinner auth-spinner--dark" aria-hidden="true" />
          <span>Verifying link…</span>
        </div>
      </AuthLayout>
    )
  }

  if (!session) {
    return (
      <AuthLayout
        eyebrow="Choose a new password"
        title="Reset link expired"
        description="This link is invalid or has already been used."
      >
        <div className="auth-form">
          <AuthAlert variant="error">
            Request a fresh password reset email and try again. Links expire after a short time for
            your security.
          </AuthAlert>
          <div className="auth-actions">
            <AuthLink className="auth-button auth-button--primary" to={AUTH_PATHS.forgotPassword}>
              Request a new link
            </AuthLink>
            <AuthLink className="auth-button auth-button--secondary" to={AUTH_PATHS.login}>
              Back to sign in
            </AuthLink>
          </div>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      eyebrow="Choose a new password"
      title="Set a new password"
      description="Pick something you haven't used before. You'll sign in again after updating it."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {formError ? <AuthAlert variant="error">{formError}</AuthAlert> : null}

        <div className="auth-field-group">
          <AuthField
            id="reset-password"
            label="New password"
            type="password"
            value={password}
            onChange={(value) => {
              setPassword(value)
              setFieldErrors((current) => ({
                ...current,
                password: undefined,
                confirmPassword: undefined,
              }))
            }}
            error={fieldErrors.password}
            placeholder="Create a new password"
            autoComplete="new-password"
            required
            disabled={submitting}
          />
          <PasswordChecklist password={password} id="reset-password-checks" />
        </div>

        <AuthField
          id="reset-confirm-password"
          label="Confirm new password"
          type="password"
          value={confirmPassword}
          onChange={(value) => {
            setConfirmPassword(value)
            setFieldErrors((current) => ({ ...current, confirmPassword: undefined }))
          }}
          error={fieldErrors.confirmPassword}
          placeholder="Repeat your new password"
          autoComplete="new-password"
          required
          disabled={submitting}
        />

        <AuthSubmitButton loading={submitting} loadingText="Updating password…">
          Update password
        </AuthSubmitButton>
      </form>
    </AuthLayout>
  )
}
