# Supabase Authentication Setup

The frontend uses Supabase Auth's email/password provider with PKCE and Supabase's own session persistence. The browser only ever receives the project URL and the **publishable** (or legacy anon/public) key. Never put a service-role or secret key in `frontend/.env` or any `VITE_*` variable.

## 1. Create a Supabase project

1. Open https://supabase.com/dashboard and sign in.
2. Create a new project and wait for provisioning to finish.
3. Note the project reference (the subdomain in `https://<ref>.supabase.co`).

## 2. Get the frontend credentials

1. Open the project.
2. Go to **Project Settings → API**.
3. Copy the **Project URL** into `VITE_SUPABASE_URL`.
4. Go to **Project Settings → API Keys** and copy the **publishable** key into `VITE_SUPABASE_ANON_KEY`. If the project shows legacy keys instead, use the **anon / public** key.

Local setup:

```bash
cp frontend/.env.example frontend/.env
# then edit frontend/.env and fill both values
```

Restart the Vite dev server after changing `frontend/.env`. `frontend/.env` is gitignored.

## 3. Enable email/password authentication

1. Open **Authentication → Providers**.
2. Enable the **Email** provider.
3. Keep **Confirm email** enabled if you want new accounts to verify their address before signing in. With it enabled, `signUp()` returns no session and the UI sends the user to `/auth/verify-email`.
4. If **Confirm email** is disabled, sign-up returns a session immediately and the UI shows the verified/signed-in state.

## 4. Configure redirect URLs

The app uses these auth routes:

- `/auth/login`
- `/auth/signup`
- `/auth/forgot-password`
- `/auth/reset-password`
- `/auth/verify-email`

Open **Authentication → URL Configuration**:

1. Set **Site URL** to the primary app origin, e.g. `http://localhost:5173` for local development.
2. Add **Redirect URLs** for every origin you use:
   - `http://localhost:5173/auth/verify-email`
   - `http://localhost:5173/auth/reset-password`
   - `https://<your-production-domain>/auth/verify-email`
   - `https://<your-production-domain>/auth/reset-password`
3. Keep each origin explicit. Do not use wildcard redirects in production.

Password reset emails redirect to `/auth/reset-password`; sign-up confirmation emails redirect to `/auth/verify-email`. The frontend exchanges the PKCE code automatically via `detectSessionInUrl: true`.

## 5. Email delivery and templates

- Auth emails use Supabase's built-in SMTP by default, which is rate-limited and intended for development. Configure a custom SMTP provider under **Project Settings → Authentication → SMTP Settings** before production.
- Review the **Confirm signup** and **Reset password** templates under **Authentication → Email Templates** so the wording matches ResumAI.
- For local email testing, Supabase's local CLI stack (Inbucket) or a test SMTP inbox works well.

## 6. Session and security behaviour

- `flowType: "pkce"`, `persistSession: true`, `autoRefreshToken: true`, `detectSessionInUrl: true` are configured in `frontend/src/lib/supabase/client.ts`.
- Session storage is managed by `@supabase/supabase-js`; the app never writes auth tokens into `localStorage` manually.
- Password validation on the client is feedback only. Supabase's Auth policies and password settings remain the enforcement layer.
- Enable leaked-password protection and a sensible minimum password length under **Authentication → Policies / Providers** if available for your project.

## 7. Production fallback routing

Route handling for `/auth/*` lives in the frontend. If you deploy to static hosting, configure a SPA fallback rewrite so `/auth/reset-password` and `/auth/verify-email` serve `index.html` directly. Vite's dev server and preview server already do this.
