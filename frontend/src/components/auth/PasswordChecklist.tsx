import { getPasswordChecks } from "@/lib/supabase/validation"

type PasswordChecklistProps = {
  password: string
  id?: string
}

export function PasswordChecklist({ password, id }: PasswordChecklistProps) {
  const checks = getPasswordChecks(password)
  return (
    <ul id={id} className="auth-checklist" aria-live="polite">
      {checks.map((check) => (
        <li
          key={check.id}
          className={check.passed ? "auth-checklist__item auth-checklist__item--passed" : "auth-checklist__item"}
        >
          <span className="auth-checklist__mark" aria-hidden="true">
            {check.passed ? (
              <svg viewBox="0 0 16 16" width="14" height="14" fill="none">
                <path
                  d="m3.5 8.4 2.8 2.8 6.2-6.4"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            ) : (
              <svg viewBox="0 0 16 16" width="14" height="14" fill="none">
                <circle cx="8" cy="8" r="3" stroke="currentColor" strokeWidth="1.6" />
              </svg>
            )}
          </span>
          <span>{check.label}</span>
          <span className="auth-sr-only">{check.passed ? " — met" : " — not met yet"}</span>
        </li>
      ))}
    </ul>
  )
}
