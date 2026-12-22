import { createClient, type SupabaseClient } from "@supabase/supabase-js"

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL as string | undefined
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined

export const SUPABASE_ENV_VARS = ["VITE_SUPABASE_URL", "VITE_SUPABASE_ANON_KEY"] as const

export class SupabaseConfigError extends Error {
  constructor(missing: string[]) {
    super(
      `Supabase is not configured. Add ${missing.join(" and ")} to frontend/.env and restart the dev server.`,
    )
    this.name = "SupabaseConfigError"
  }
}

export function isSupabaseConfigured(): boolean {
  return Boolean(supabaseUrl?.trim() && supabaseAnonKey?.trim())
}

export function getMissingSupabaseEnvVars(): string[] {
  const missing: string[] = []
  if (!supabaseUrl?.trim()) missing.push("VITE_SUPABASE_URL")
  if (!supabaseAnonKey?.trim()) missing.push("VITE_SUPABASE_ANON_KEY")
  return missing
}

let client: SupabaseClient | null = null

/**
 * Returns the shared browser Supabase client.
 * Only the public URL and publishable/anon key belong here — never a service-role key.
 */
export function getSupabaseClient(): SupabaseClient {
  const missing = getMissingSupabaseEnvVars()
  if (missing.length > 0) {
    throw new SupabaseConfigError(missing)
  }
  if (!client) {
    client = createClient(supabaseUrl as string, supabaseAnonKey as string, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
        flowType: "pkce",
      },
    })
  }
  return client
}
