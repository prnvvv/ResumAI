import { lazy, Suspense, useEffect, useState } from "react"
import { isAuthPath } from "@/pages/auth/router"
import { isBuilderPath } from "@/pages/builder/routes"
import LandingPage from "@/pages/landing/LandingPage"

const AuthApp = lazy(() => import("@/pages/auth/AuthApp"))
const BuilderApp = lazy(() => import("@/pages/builder/BuilderApp"))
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

  if (isBuilderPath(path) || isAuthPath(path)) {
    return (
      <Suspense fallback={null}>
        {isBuilderPath(path) ? <BuilderApp /> : <AuthApp />}
      </Suspense>
    )
  }
  return <LandingPage />
}
