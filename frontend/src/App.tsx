import { lazy, Suspense, useEffect, useState } from "react"
import { isAuthPath } from "@/pages/auth/router"
import LandingPage from "@/pages/landing/LandingPage"

const AuthApp = lazy(() => import("@/pages/auth/AuthApp"))
const UploadPage = lazy(() => import("@/pages/upload/UploadPage"))

function normalizePath(pathname: string): string {
  const trimmed = pathname.replace(/\/+$/, "")
  return trimmed === "" ? "/" : trimmed
}

function readPath(): string {
  return normalizePath(window.location.pathname)
}

export default function App() {
  const [path, setPath] = useState(readPath)

  useEffect(() => {
    const sync = () => setPath(readPath())
    window.addEventListener("popstate", sync)
    return () => window.removeEventListener("popstate", sync)
  }, [])

  if (path === "/upload") {
    return (
      <Suspense fallback={null}>
        <UploadPage />
      </Suspense>
    )
  }

  if (!isAuthPath(path)) {
    return <LandingPage />
  }
  return (
    <Suspense fallback={null}>
      <AuthApp />
    </Suspense>
  )
}
