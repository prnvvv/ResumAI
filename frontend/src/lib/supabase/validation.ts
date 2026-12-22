export const PASSWORD_MIN_LENGTH = 8

export function normalizeEmail(email: string): string {
  return email.trim().toLowerCase()
}

export function validateFullName(name: string): string | undefined {
  const trimmed = name.trim()
  if (!trimmed) return "Enter your full name."
  if (trimmed.length < 2) return "Name must be at least 2 characters."
  if (trimmed.length > 100) return "Name must be 100 characters or fewer."
  return undefined
}

export function validateEmail(email: string): string | undefined {
  const normalized = normalizeEmail(email)
  if (!normalized) return "Enter your email address."
  if (normalized.length > 254) return "Email address is too long."
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalized)) {
    return "Enter a valid email address, like name@example.com."
  }
  return undefined
}

export type PasswordCheck = {
  id: "length" | "letter" | "number"
  label: string
  passed: boolean
}

export function getPasswordChecks(password: string): PasswordCheck[] {
  return [
    {
      id: "length",
      label: `At least ${PASSWORD_MIN_LENGTH} characters`,
      passed: password.length >= PASSWORD_MIN_LENGTH,
    },
    {
      id: "letter",
      label: "At least one letter",
      passed: /[a-zA-Z]/.test(password),
    },
    {
      id: "number",
      label: "At least one number",
      passed: /\d/.test(password),
    },
  ]
}

export function validatePassword(password: string): string | undefined {
  if (!password) return "Enter a password."
  const checks = getPasswordChecks(password)
  if (checks.some((check) => !check.passed)) {
    return `Password needs ${PASSWORD_MIN_LENGTH}+ characters, a letter and a number.`
  }
  if (password.length > 72) return "Password must be 72 characters or fewer."
  return undefined
}

export function validatePasswordConfirmation(
  password: string,
  confirmation: string,
): string | undefined {
  if (!confirmation) return "Confirm your password."
  if (password !== confirmation) return "Passwords do not match."
  return undefined
}
