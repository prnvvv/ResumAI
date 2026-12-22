import { lazy, Suspense } from "react"
import LandingPage from "@/pages/landing/LandingPage"
import { isAuthPath } from "@/pages/auth/router"

const AuthApp = lazy(() => import("@/pages/auth/AuthApp"))

export default function App() {
  if (!isAuthPath(window.location.pathname)) {
    return <LandingPage />
  }
  return (
    <Suspense fallback={null}>
      <AuthApp />
    </Suspense>
  )
}
