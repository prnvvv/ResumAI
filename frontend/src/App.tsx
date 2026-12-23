import { lazy, Suspense } from "react"
import BunkumWordmarkHeroDemo from "@/components/ui/demo"
import { isAuthPath } from "@/pages/auth/router"

const AuthApp = lazy(() => import("@/pages/auth/AuthApp"))
const UploadPage = lazy(() => import("@/pages/upload/UploadPage"))

function normalizePath(pathname: string): string {
  const trimmed = pathname.replace(/\/+$/, "")
  return trimmed === "" ? "/" : trimmed
}

export default function App() {
  const path = normalizePath(window.location.pathname)

  if (path === "/upload") {
    return (
      <Suspense fallback={null}>
        <UploadPage />
      </Suspense>
    )
  }

  if (!isAuthPath(path)) {
    return <BunkumWordmarkHeroDemo />
  }
  return (
    <Suspense fallback={null}>
      <AuthApp />
    </Suspense>
  )
}
