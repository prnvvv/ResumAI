import { useId, useState } from "react"
import { signOut } from "@/lib/supabase/auth"
import { AUTH_PATHS, navigate } from "@/pages/auth/router"

type SignOutButtonProps = {
  className?: string
  label?: string
}

export function SignOutButton({ className, label = "Sign out" }: SignOutButtonProps) {
  const [signingOut, setSigningOut] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const errorId = useId()

  const handleSignOut = async () => {
    setSigningOut(true)
    setError(null)
    const result = await signOut()
    if (!result.ok) {
      setSigningOut(false)
      setError(result.message)
      return
    }
    navigate(AUTH_PATHS.login, { replace: true })
  }

  return (
    <>
      <button
        type="button"
        className={className}
        disabled={signingOut}
        aria-busy={signingOut}
        aria-describedby={error ? errorId : undefined}
        onClick={() => void handleSignOut()}
      >
        {signingOut ? "Signing out…" : error ? "Retry sign out" : label}
      </button>
      {error ? (
        <span id={errorId} className="sr-only" role="alert">
          {error}
        </span>
      ) : null}
    </>
  )
}
