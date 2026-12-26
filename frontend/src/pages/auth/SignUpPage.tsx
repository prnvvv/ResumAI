import { useState, type FormEvent } from "react"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthField } from "@/components/auth/AuthField"
import { AuthLayout } from "@/components/auth/AuthLayout"
import { AuthLink } from "@/components/auth/AuthLink"
import { AuthSubmitButton } from "@/components/auth/AuthSubmitButton"
import { PasswordChecklist } from "@/components/auth/PasswordChecklist"
import { signUpWithEmail } from "@/lib/supabase/auth"
import {
  validateEmail,
  validateFullName,
  validatePassword,
  validatePasswordConfirmation,
} from "@/lib/supabase/validation"
import { AUTH_PATHS, SIGNED_IN_PATH, navigate } from "./router"

type FieldErrors = {
  fullName?: string
  email?: string
  password?: string
  confirmPassword?: string
}

export function SignUpPage() {
  const [fullName, setFullName] = useState("")
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const validate = (): FieldErrors => {
    const errors: FieldErrors = {}
    const nameError = validateFullName(fullName)
    if (nameError) errors.fullName = nameError
    const emailError = validateEmail(email)
    if (emailError) errors.email = emailError
    const passwordError = validatePassword(password)
    if (passwordError) errors.password = passwordError
    const confirmError = validatePasswordConfirmation(password, confirmPassword)
    if (confirmError) errors.confirmPassword = confirmError
    return errors
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFormError(null)
    const errors = validate()
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return

    setSubmitting(true)
    const result = await signUpWithEmail({ fullName, email, password })
    setSubmitting(false)

    if (!result.ok) {
      setFormError(result.message)
      return
    }

    if (result.data.needsEmailVerification) {
      navigate(
        `${AUTH_PATHS.verifyEmail}?email=${encodeURIComponent(email.trim().toLowerCase())}`,
        { replace: true },
      )
    } else {
      navigate(SIGNED_IN_PATH, { replace: true })
    }
  }

  const clearError = (key: keyof FieldErrors) => {
    if (fieldErrors[key]) setFieldErrors((current) => ({ ...current, [key]: undefined }))
  }

  return (
    <AuthLayout
      eyebrow="Create your account"
      title="Start with your resume"
      description="Create a free account to save analyses, tailor versions and keep your history in one place."
    >
      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        {formError ? <AuthAlert variant="error">{formError}</AuthAlert> : null}

        <AuthField
          id="signup-name"
          label="Full name"
          type="text"
          value={fullName}
          onChange={(value) => {
            setFullName(value)
            clearError("fullName")
          }}
          error={fieldErrors.fullName}
          placeholder="Ada Lovelace"
          autoComplete="name"
          required
          disabled={submitting}
        />

        <AuthField
          id="signup-email"
          label="Email address"
          type="email"
          value={email}
          onChange={(value) => {
            setEmail(value)
            clearError("email")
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
            id="signup-password"
            label="Password"
            type="password"
            value={password}
            onChange={(value) => {
              setPassword(value)
              clearError("password")
              clearError("confirmPassword")
            }}
            error={fieldErrors.password}
            placeholder="Create a password"
            autoComplete="new-password"
            required
            disabled={submitting}
          />
          <PasswordChecklist password={password} id="signup-password-checks" />
        </div>

        <AuthField
          id="signup-confirm-password"
          label="Confirm password"
          type="password"
          value={confirmPassword}
          onChange={(value) => {
            setConfirmPassword(value)
            clearError("confirmPassword")
          }}
          error={fieldErrors.confirmPassword}
          placeholder="Repeat your password"
          autoComplete="new-password"
          required
          disabled={submitting}
        />

        <AuthSubmitButton loading={submitting} loadingText="Creating account…">
          Create account
        </AuthSubmitButton>
      </form>

      <div className="auth-card__switch">
        <AuthLink className="auth-button auth-button--secondary" to={AUTH_PATHS.login}>
          Already have an account
        </AuthLink>
      </div>
    </AuthLayout>
  )
}
