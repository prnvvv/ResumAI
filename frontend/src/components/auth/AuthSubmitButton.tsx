import type { ReactNode } from "react"

type AuthSubmitButtonProps = {
  loading: boolean
  loadingText: string
  children: ReactNode
}

export function AuthSubmitButton({ loading, loadingText, children }: AuthSubmitButtonProps) {
  return (
    <button type="submit" className="auth-button auth-button--primary" disabled={loading} aria-busy={loading}>
      {loading ? <span className="auth-spinner" aria-hidden="true" /> : null}
      <span>{loading ? loadingText : children}</span>
    </button>
  )
}
