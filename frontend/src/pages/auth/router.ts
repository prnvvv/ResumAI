import { useEffect, useState } from "react"

export const AUTH_PATHS = {
  login: "/auth/login",
  signup: "/auth/signup",
  forgotPassword: "/auth/forgot-password",
  resetPassword: "/auth/reset-password",
  verifyEmail: "/auth/verify-email",
} as const

/** Main app destination after sign-in. */
export const SIGNED_IN_PATH = "/dashboard"

export type AuthLocation = {
  pathname: string
  search: string
}

function readLocation(): AuthLocation {
  return {
    pathname: window.location.pathname.replace(/\/+$/, "") || "/",
    search: window.location.search,
  }
}

export function navigate(to: string, options?: { replace?: boolean }): void {
  if (options?.replace) {
    window.history.replaceState({}, "", to)
  } else {
    window.history.pushState({}, "", to)
  }
  window.dispatchEvent(new PopStateEvent("popstate"))
}

export function isAuthPath(pathname: string): boolean {
  const normalized = pathname.replace(/\/+$/, "") || "/"
  return normalized === "/auth" || normalized.startsWith("/auth/")
}

export function useAuthLocation(): AuthLocation {
  const [location, setLocation] = useState<AuthLocation>(() => readLocation())

  useEffect(() => {
    const sync = () => setLocation(readLocation())
    window.addEventListener("popstate", sync)
    return () => window.removeEventListener("popstate", sync)
  }, [])

  return location
}
