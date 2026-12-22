import type { AuthError, Session, User } from "@supabase/supabase-js"
import { getSupabaseClient, SupabaseConfigError } from "./client"
import { normalizeEmail } from "./validation"

export type AuthResult<T> = { ok: true; data: T } | { ok: false; message: string }

type SignUpData = {
  user: User | null
  session: Session | null
  needsEmailVerification: boolean
}

export function getAuthRedirectUrl(path: string): string {
  return `${window.location.origin}${path}`
}

function mapAuthError(error: AuthError | Error | null | undefined): string {
  if (!error) return "Something went wrong. Please try again."
  if (error instanceof SupabaseConfigError) return error.message

  const code = "code" in error && typeof error.code === "string" ? error.code : undefined
  const message = error.message || ""

  switch (code) {
    case "invalid_credentials":
      return "Email or password is incorrect."
    case "email_not_confirmed":
      return "Check your email and confirm your address before signing in."
    case "user_already_exists":
    case "email_exists":
      return "An account with this email already exists. Try signing in instead."
    case "weak_password":
      return "That password is too weak. Use at least 8 characters with a letter and a number."
    case "over_request_rate_limit":
    case "over_email_send_rate_limit":
      return "Too many attempts. Wait a moment and try again."
    case "same_password":
      return "Choose a password different from your current one."
    case "session_not_found":
      return "This reset link has expired. Request a new password reset email."
    case "validation_failed":
      return "Check the details you entered and try again."
  }

  const lower = message.toLowerCase()
  if (lower.includes("invalid login credentials")) return "Email or password is incorrect."
  if (lower.includes("email not confirmed")) {
    return "Check your email and confirm your address before signing in."
  }
  if (lower.includes("already registered") || lower.includes("already exists")) {
    return "An account with this email already exists. Try signing in instead."
  }
  if (lower.includes("failed to fetch") || lower.includes("network")) {
    return "Could not reach the authentication service. Check your connection and try again."
  }
  return message || "Something went wrong. Please try again."
}

function failure(error: AuthError | Error | null | undefined): { ok: false; message: string } {
  return { ok: false, message: mapAuthError(error) }
}

export async function signUpWithEmail(input: {
  fullName: string
  email: string
  password: string
}): Promise<AuthResult<SignUpData>> {
  try {
    const supabase = getSupabaseClient()
    const { data, error } = await supabase.auth.signUp({
      email: normalizeEmail(input.email),
      password: input.password,
      options: {
        data: { full_name: input.fullName.trim() },
        emailRedirectTo: getAuthRedirectUrl("/auth/verify-email"),
      },
    })
    if (error) return failure(error)
    return {
      ok: true,
      data: {
        user: data.user,
        session: data.session,
        needsEmailVerification: !data.session,
      },
    }
  } catch (error) {
    return failure(error instanceof Error ? error : null)
  }
}

export async function signInWithEmail(
  email: string,
  password: string,
): Promise<AuthResult<Session>> {
  try {
    const supabase = getSupabaseClient()
    const { data, error } = await supabase.auth.signInWithPassword({
      email: normalizeEmail(email),
      password,
    })
    if (error) return failure(error)
    if (!data.session) return { ok: false, message: "Sign in failed. Please try again." }
    return { ok: true, data: data.session }
  } catch (error) {
    return failure(error instanceof Error ? error : null)
  }
}

export async function signOut(): Promise<AuthResult<null>> {
  try {
    const supabase = getSupabaseClient()
    const { error } = await supabase.auth.signOut()
    if (error) return failure(error)
    return { ok: true, data: null }
  } catch (error) {
    return failure(error instanceof Error ? error : null)
  }
}

export async function sendPasswordResetEmail(email: string): Promise<AuthResult<null>> {
  try {
    const supabase = getSupabaseClient()
    const { error } = await supabase.auth.resetPasswordForEmail(normalizeEmail(email), {
      redirectTo: getAuthRedirectUrl("/auth/reset-password"),
    })
    if (error) return failure(error)
    return { ok: true, data: null }
  } catch (error) {
    return failure(error instanceof Error ? error : null)
  }
}

export async function updatePassword(password: string): Promise<AuthResult<User>> {
  try {
    const supabase = getSupabaseClient()
    const { data, error } = await supabase.auth.updateUser({ password })
    if (error) return failure(error)
    if (!data.user) return { ok: false, message: "Could not update your password. Try again." }
    return { ok: true, data: data.user }
  } catch (error) {
    return failure(error instanceof Error ? error : null)
  }
}

export async function resendVerificationEmail(email: string): Promise<AuthResult<null>> {
  try {
    const supabase = getSupabaseClient()
    const { error } = await supabase.auth.resend({
      type: "signup",
      email: normalizeEmail(email),
      options: { emailRedirectTo: getAuthRedirectUrl("/auth/verify-email") },
    })
    if (error) return failure(error)
    return { ok: true, data: null }
  } catch (error) {
    return failure(error instanceof Error ? error : null)
  }
}
