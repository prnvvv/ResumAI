import { useState, type InputHTMLAttributes } from "react"

type AuthFieldProps = Omit<InputHTMLAttributes<HTMLInputElement>, "onChange" | "id"> & {
  id: string
  label: string
  value: string
  onChange: (value: string) => void
  error?: string
  hint?: string
}

export function AuthField({
  id,
  label,
  type = "text",
  value,
  onChange,
  error,
  hint,
  ...inputProps
}: AuthFieldProps) {
  const [visible, setVisible] = useState(false)
  const isPassword = type === "password"
  const resolvedType = isPassword && visible ? "text" : type
  const errorId = `${id}-error`
  const hintedId = `${id}-hint`
  const describedBy = [hint ? hintedId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined

  return (
    <div className={["auth-field", error ? "auth-field--invalid" : null].filter(Boolean).join(" ")}>
      <label htmlFor={id} className="auth-field__label">
        {label}
      </label>
      <div className={isPassword ? "auth-field__control auth-field__control--password" : "auth-field__control"}>
        <input
          id={id}
          type={resolvedType}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="auth-field__input"
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...inputProps}
        />
        {isPassword ? (
          <button
            type="button"
            className="auth-field__toggle"
            onClick={() => setVisible((current) => !current)}
            aria-label={visible ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
            aria-pressed={visible}
            disabled={inputProps.disabled}
          >
            {visible ? (
              <svg viewBox="0 0 24 24" width="20" height="20" fill="none" aria-hidden="true">
                <path
                  d="M3 3l18 18M10.6 5.2A10.6 10.6 0 0 1 12 5c5.2 0 8.6 4.6 9.7 6.4a1 1 0 0 1 0 1.2 14.3 14.3 0 0 1-3 3.5M6.4 6.6A14.5 14.5 0 0 0 2.3 11.4a1 1 0 0 0 0 1.2C3.4 14.4 6.8 19 12 19c1.6 0 3.1-.4 4.4-1.1M9.9 9.9a3 3 0 0 0 4.2 4.2"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            ) : (
              <svg viewBox="0 0 24 24" width="20" height="20" fill="none" aria-hidden="true">
                <path
                  d="M2.3 11.4C3.4 9.6 6.8 5 12 5s8.6 4.6 9.7 6.4a1 1 0 0 1 0 1.2C20.6 14.4 17.2 19 12 19s-8.6-4.6-9.7-7.6a1 1 0 0 1 0 0Z"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinejoin="round"
                />
                <circle cx="12" cy="12" r="3" stroke="currentColor" strokeWidth="1.8" />
              </svg>
            )}
          </button>
        ) : null}
      </div>
      {hint && !error ? (
        <p id={hintedId} className="auth-field__hint">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} className="auth-field__error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  )
}
