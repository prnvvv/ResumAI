const GUEST_SESSION_KEY = "resumai.guestUpload.v1"

export type GuestSession = {
  documentId: string
  guestToken: string
}

/**
 * Keeps the current guest upload reference only for this browser session.
 * Nothing is written to localStorage, so closing the tab/session drops the
 * reference; the backend still enforces token authorization and expiry.
 */
export function saveGuestSession(session: GuestSession): void {
  try {
    window.sessionStorage.setItem(GUEST_SESSION_KEY, JSON.stringify(session))
  } catch {
    // Storage can be unavailable (private mode/quota); the in-memory state still works.
  }
}

export function loadGuestSession(): GuestSession | null {
  try {
    const raw = window.sessionStorage.getItem(GUEST_SESSION_KEY)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (!parsed || typeof parsed !== "object") return null
    const candidate = parsed as Partial<GuestSession>
    if (typeof candidate.documentId !== "string" || typeof candidate.guestToken !== "string") {
      return null
    }
    return { documentId: candidate.documentId, guestToken: candidate.guestToken }
  } catch {
    return null
  }
}

export function clearGuestSession(): void {
  try {
    window.sessionStorage.removeItem(GUEST_SESSION_KEY)
  } catch {
    // Ignore unavailable storage.
  }
}
