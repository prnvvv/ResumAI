import { useEffect, useState } from "react"
import type { Session, User } from "@supabase/supabase-js"
import { getSupabaseClient, isSupabaseConfigured } from "./client"

type AuthSessionState = {
  session: Session | null
  user: User | null
  loading: boolean
}

/**
 * Subscribes to Supabase's own session storage and auth state changes.
 * Tokens are never read from or written to localStorage manually here.
 */
export function useAuthSession(): AuthSessionState {
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(isSupabaseConfigured())

  useEffect(() => {
    if (!isSupabaseConfigured()) return

    let active = true
    let unsubscribe: (() => void) | undefined

    try {
      const supabase = getSupabaseClient()
      supabase.auth
        .getSession()
        .then(({ data }) => {
          if (!active) return
          setSession(data.session)
          setLoading(false)
        })
        .catch(() => {
          if (active) setLoading(false)
        })

      const { data } = supabase.auth.onAuthStateChange((_event, nextSession) => {
        if (!active) return
        setSession(nextSession)
        setLoading(false)
      })
      unsubscribe = () => data.subscription.unsubscribe()
    } catch {
      queueMicrotask(() => {
        if (active) setLoading(false)
      })
    }

    return () => {
      active = false
      unsubscribe?.()
    }
  }, [])

  return { session, user: session?.user ?? null, loading }
}
