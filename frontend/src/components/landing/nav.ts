import type { MouseEvent } from "react"
import { navigate } from "@/pages/auth/router"

function allowsModifiedClick(event: MouseEvent<HTMLAnchorElement>): boolean {
  return event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0
}

/** Client-side navigation for real app routes (falls back to the browser for modified clicks). */
export function handleRoute(to: string) {
  return (event: MouseEvent<HTMLAnchorElement>) => {
    if (allowsModifiedClick(event)) return
    event.preventDefault()
    navigate(to)
  }
}

/** Placeholder links for sections that do not exist yet; keeps the page from jumping to "#". */
export function handlePlaceholder(event: MouseEvent<HTMLAnchorElement>) {
  event.preventDefault()
}
