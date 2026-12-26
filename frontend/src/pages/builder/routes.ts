import { navigate } from "@/pages/auth/router"

export function builderPath(resumeId: string): string {
  return `/resumes/${encodeURIComponent(resumeId)}`
}

export function isBuilderPath(pathname: string): boolean {
  const normalized = pathname.replace(/\/+$/, "") || "/"
  return normalized === "/resumes" || normalized.startsWith("/resumes/")
}

export type BuilderRoute =
  | { kind: "dashboard" }
  | { kind: "builder"; resumeId: string }
  | { kind: "not_found" }

export function parseBuilderPath(pathname: string): BuilderRoute {
  const normalized = pathname.replace(/\/+$/, "") || "/"
  if (normalized === "/resumes") return { kind: "dashboard" }
  const match = /^\/resumes\/([^/]+)$/.exec(normalized)
  if (!match) return { kind: "not_found" }
  try {
    const resumeId = decodeURIComponent(match[1])
    return resumeId ? { kind: "builder", resumeId } : { kind: "not_found" }
  } catch {
    return { kind: "not_found" }
  }
}

export function goToBuilderPath(to: string, replace = false): void {
  navigate(to, { replace })
}
