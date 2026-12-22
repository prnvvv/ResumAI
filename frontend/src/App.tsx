import { lazy, Suspense } from "react"
import BunkumWordmarkHeroDemo from "@/components/ui/demo"
import { isAuthPath } from "@/pages/auth/router"

const AuthApp = lazy(() => import("@/pages/auth/AuthApp"))

export default function App() {
  if (!isAuthPath(window.location.pathname)) {
    return <BunkumWordmarkHeroDemo />
  }
  return (
    <Suspense fallback={null}>
      <AuthApp />
    </Suspense>
  )
}
