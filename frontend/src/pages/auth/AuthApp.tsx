import { useEffect } from "react"
import "@/styles/auth/auth.css"
import { AuthAlert } from "@/components/auth/AuthAlert"
import { AuthLayout } from "@/components/auth/AuthLayout"
import { AuthLink } from "@/components/auth/AuthLink"
import { ForgotPasswordPage } from "./ForgotPasswordPage"
import { LoginPage } from "./LoginPage"
import { ResetPasswordPage } from "./ResetPasswordPage"
import { SignUpPage } from "./SignUpPage"
import { VerifyEmailPage } from "./VerifyEmailPage"
import { AUTH_PATHS, navigate, useAuthLocation } from "./router"

const ROUTES = [
  { path: AUTH_PATHS.login, title: "Sign in", component: LoginPage },
  { path: AUTH_PATHS.signup, title: "Create account", component: SignUpPage },
  { path: AUTH_PATHS.forgotPassword, title: "Forgot password", component: ForgotPasswordPage },
  { path: AUTH_PATHS.resetPassword, title: "Reset password", component: ResetPasswordPage },
  { path: AUTH_PATHS.verifyEmail, title: "Verify email", component: VerifyEmailPage },
] as const

export default function AuthApp() {
  const { pathname } = useAuthLocation()

  useEffect(() => {
    if (pathname === "/auth" || pathname === "/auth/") {
      navigate(AUTH_PATHS.signup, { replace: true })
    }
  }, [pathname])

  const route = ROUTES.find((item) => item.path === pathname)

  useEffect(() => {
    document.title = route ? `${route.title} · ResumAI` : "Page not found · ResumAI"
  }, [route])

  if (route) {
    const Page = route.component
    return <Page />
  }

  if (pathname === "/auth") return null

  return (
    <AuthLayout
      eyebrow="Not found"
      title="This page doesn't exist"
      description="The authentication page you were looking for may have moved."
    >
      <div className="auth-form">
        <AuthAlert variant="info">
          Check the address, or head back to sign in to continue.
        </AuthAlert>
        <AuthLink className="auth-button auth-button--primary" to={AUTH_PATHS.login}>
          Go to sign in
        </AuthLink>
      </div>
    </AuthLayout>
  )
}
