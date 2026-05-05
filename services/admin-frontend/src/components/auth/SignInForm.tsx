// services/admin-frontend/src/components/auth/SignInForm.tsx
//
// D-33 Login form. Uses react-hook-form + zod (D-36) and the documented
// raw-fetch convention exception (RESEARCH §"Phase 7 security checklist"
// item 4): every other admin REST call goes through apiClient.apiFetch,
// but the pre-auth POST /api/admin/auth/login has no JWT yet to send,
// and a 401 here MUST render inline (NOT redirect to /login from /login).
//
// Backend wire (Phase 3 D-10, services/backend/app/api/admin/auth.py):
//   POST /api/admin/auth/login  body {email, password}
//     200 {access_token: string, expires_at: number}
//     401 invalid credentials
//
// Open-redirect mitigation (RESEARCH §"Security Domain" line 2197):
//   sanitizeRedirect rejects anything that doesn't start with "/" or that
//   starts with "//" (protocol-relative URLs). Tests cover //evil.com and
//   javascript:alert(1) sanitization to /dashboard.
import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate, useSearchParams } from "react-router";
import { z } from "zod";
import type { LoginResponse } from "../../types/api";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password required"),
});
type FormData = z.infer<typeof schema>;

/**
 * Reject anything that isn't a server-relative path. Keeps the navigate
 * target inside the admin SPA: rejects "//evil.com" (protocol-relative),
 * "javascript:alert(1)" (no leading "/"), and "https://evil.com" (no
 * leading "/"). Returns "/dashboard" for any rejection or null input.
 *
 * Source: RESEARCH §"Security Domain" line 2197 verbatim.
 */
function sanitizeRedirect(raw: string | null): string {
  if (!raw) return "/dashboard";
  if (!raw.startsWith("/") || raw.startsWith("//")) return "/dashboard";
  return raw;
}

export default function SignInForm() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const redirectRaw = searchParams.get("redirect");
  const redirect = sanitizeRedirect(redirectRaw);
  // The "Session expired — please sign in." callout fires whenever the URL
  // carries a ?redirect= query param — that's the signal that the user landed
  // here from a protected route (either via ProtectedRoute or apiClient 401).
  const showSessionExpired = redirectRaw !== null;

  const form = useForm<FormData>({ resolver: zodResolver(schema) });
  const [serverError, setServerError] = useState<string | null>(null);

  const onSubmit = async (data: FormData) => {
    setServerError(null);
    try {
      // PRE-AUTH: raw fetch is the documented convention exception (07-06's
      // apiClient adds Authorization: Bearer ${jwt} which we don't have yet).
      const res = await fetch(
        `${import.meta.env.VITE_BACKEND_URL}/api/admin/auth/login`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        },
      );
      if (res.status === 401) {
        setServerError("Wrong email or password.");
        return;
      }
      if (!res.ok) {
        setServerError(
          "We couldn't reach the server. Check your connection and try again.",
        );
        return;
      }
      const body = (await res.json()) as LoginResponse;
      localStorage.setItem("jwt", body.access_token);
      navigate(redirect);
    } catch {
      setServerError(
        "We couldn't reach the server. Check your connection and try again.",
      );
    }
  };

  return (
    <form
      onSubmit={form.handleSubmit(onSubmit)}
      className="space-y-4 max-w-md w-full"
      noValidate
    >
      {showSessionExpired && (
        <p className="text-sm text-gray-500 dark:text-gray-400 border-l-2 border-brand-500 pl-3">
          Session expired — please sign in.
        </p>
      )}
      <div>
        <label
          htmlFor="email"
          className="block text-xs font-normal mb-1 text-gray-700 dark:text-gray-300"
        >
          Email
        </label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          {...form.register("email")}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
          aria-invalid={!!form.formState.errors.email}
        />
        {form.formState.errors.email && (
          <p role="alert" className="mt-1 text-sm text-error-500">
            {form.formState.errors.email.message}
          </p>
        )}
      </div>
      <div>
        <label
          htmlFor="password"
          className="block text-xs font-normal mb-1 text-gray-700 dark:text-gray-300"
        >
          Password
        </label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          {...form.register("password")}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-dark px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
          aria-invalid={!!form.formState.errors.password}
        />
        {form.formState.errors.password && (
          <p role="alert" className="mt-1 text-sm text-error-500">
            {form.formState.errors.password.message}
          </p>
        )}
      </div>
      {serverError && (
        <p role="alert" className="text-sm text-error-500">
          {serverError}
        </p>
      )}
      <button
        type="submit"
        disabled={form.formState.isSubmitting}
        className="w-full rounded-lg bg-brand-500 hover:bg-brand-600 disabled:bg-gray-200 dark:disabled:bg-gray-700 text-white font-semibold py-3 transition-colors"
      >
        {form.formState.isSubmitting ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
