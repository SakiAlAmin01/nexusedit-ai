"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/button";
import { TextField } from "@/components/text-field";
import { useAuthStore } from "@/features/auth/auth-store";
import {
  loginSchema,
  mfaChallengeSchema,
  type LoginFormValues,
  type MfaChallengeFormValues,
} from "@/features/auth/schemas";
import { fetchCurrentUser, login } from "@/services/auth-service";
import { ApiError } from "@/types/api";

/**
 * Two-step login: password first, then (only if the account requires it) an
 * MFA code. The backend signals this by returning `MFA_REQUIRED` rather
 * than accepting the password alone -- see
 * backend/src/api/v1/auth/README.md's error codes table.
 */
export function LoginForm() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [mfaPending, setMfaPending] = useState<{ email: string; password: string } | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const passwordForm = useForm<LoginFormValues>({ resolver: zodResolver(loginSchema) });
  const mfaForm = useForm<MfaChallengeFormValues>({ resolver: zodResolver(mfaChallengeSchema) });

  async function completeLogin(email: string, password: string, mfaCode?: string) {
    setFormError(null);
    try {
      const { accessToken } = await login({ email, password, mfaCode });
      const profile = await fetchCurrentUser(accessToken);
      setSession(accessToken, profile);
      router.push("/dashboard");
    } catch (error) {
      if (error instanceof ApiError && error.code === "MFA_REQUIRED") {
        setMfaPending({ email, password });
        return;
      }
      if (error instanceof ApiError) {
        setFormError(error.message);
        return;
      }
      setFormError("Something went wrong. Please try again.");
    }
  }

  if (mfaPending) {
    return (
      <form
        onSubmit={mfaForm.handleSubmit((values) =>
          completeLogin(mfaPending.email, mfaPending.password, values.code),
        )}
        className="flex flex-col gap-5"
      >
        <div>
          <h1 className="font-display text-h4 text-neutral-500">Enter your verification code</h1>
          <p className="mt-1 text-body-sm text-neutral-500">
            Open your authenticator app and enter the 6-digit code for this account.
          </p>
        </div>
        <TextField
          label="Verification code"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          error={mfaForm.formState.errors.code?.message}
          {...mfaForm.register("code")}
        />
        {formError ? <p className="text-body-sm text-red-500">{formError}</p> : null}
        <Button type="submit" size="lg" disabled={mfaForm.formState.isSubmitting}>
          {mfaForm.formState.isSubmitting ? "Verifying..." : "Verify"}
        </Button>
        <button
          type="button"
          onClick={() => setMfaPending(null)}
          className="text-body-sm text-neutral-500 hover:text-primary-500"
        >
          Back to login
        </button>
      </form>
    );
  }

  return (
    <form
      onSubmit={passwordForm.handleSubmit((values) => completeLogin(values.email, values.password))}
      className="flex flex-col gap-5"
    >
      <div>
        <h1 className="font-display text-h4 text-neutral-500">Log in</h1>
        <p className="mt-1 text-body-sm text-neutral-500">Welcome back.</p>
      </div>
      <TextField
        label="Email"
        type="email"
        autoComplete="email"
        error={passwordForm.formState.errors.email?.message}
        {...passwordForm.register("email")}
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="current-password"
        error={passwordForm.formState.errors.password?.message}
        {...passwordForm.register("password")}
      />
      {formError ? <p className="text-body-sm text-red-500">{formError}</p> : null}
      <Button type="submit" size="lg" disabled={passwordForm.formState.isSubmitting}>
        {passwordForm.formState.isSubmitting ? "Logging in..." : "Log in"}
      </Button>
      <p className="text-center text-body-sm text-neutral-500">
        Don&apos;t have an account?{" "}
        <Link href="/register" className="text-primary-500 hover:underline">
          Sign up
        </Link>
      </p>
    </form>
  );
}
