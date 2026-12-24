import type { ReactNode } from "react"

type AuthAlertProps = {
  variant: "error" | "success" | "info"
  children: ReactNode
  className?: string
}

export function AuthAlert({ variant, children, className }: AuthAlertProps) {
  return (
    <div
      className={["auth-alert", `auth-alert--${variant}`, className].filter(Boolean).join(" ")}
      role={variant === "error" ? "alert" : "status"}
      aria-live={variant === "error" ? "assertive" : "polite"}
    >
      <span className="auth-alert__icon" aria-hidden="true">
        {variant === "error" ? (
          <svg viewBox="0 0 20 20" width="18" height="18" fill="none">
            <circle cx="10" cy="10" r="8" stroke="currentColor" strokeWidth="1.8" />
            <path d="M10 6v5M10 13.5v.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        ) : variant === "success" ? (
          <svg viewBox="0 0 20 20" width="18" height="18" fill="none">
            <circle cx="10" cy="10" r="8" stroke="currentColor" strokeWidth="1.8" />
            <path
              d="m6.5 10.2 2.3 2.3 4.7-5"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        ) : (
          <svg viewBox="0 0 20 20" width="18" height="18" fill="none">
            <circle cx="10" cy="10" r="8" stroke="currentColor" strokeWidth="1.8" />
            <path d="M10 9v5M10 6.3v.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        )}
      </span>
      <div className="auth-alert__body">{children}</div>
    </div>
  )
}
