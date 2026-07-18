"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/button";
import { TextField } from "@/components/text-field";
import { registerSchema, type RegisterFormValues } from "@/features/auth/schemas";
import { register as registerAccount } from "@/services/auth-service";
import { ApiError } from "@/types/api";

export function RegisterForm() {
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const form = useForm<RegisterFormValues>({ resolver: zodResolver(registerSchema) });

  async function onSubmit(values: RegisterFormValues) {
    setFormError(null);
    try {
      await registerAccount({ fullName: values.fullName, email: values.email, password: values.password });
      router.push(`/login?registered=1`);
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Something went wrong. Please try again.");
    }
  }

  return (
    <form onSubmit={form.handleSubmit(onSubmit)} className="flex flex-col gap-5">
      <div>
        <h1 className="font-display text-h4 text-neutral-500">Create your account</h1>
        <p className="mt-1 text-body-sm text-neutral-500">Start removing backgrounds in minutes.</p>
      </div>
      <TextField
        label="Full name"
        autoComplete="name"
        error={form.formState.errors.fullName?.message}
        {...form.register("fullName")}
      />
      <TextField
        label="Email"
        type="email"
        autoComplete="email"
        error={form.formState.errors.email?.message}
        {...form.register("email")}
      />
      <TextField
        label="Password"
        type="password"
        autoComplete="new-password"
        error={form.formState.errors.password?.message}
        {...form.register("password")}
      />
      <TextField
        label="Confirm password"
        type="password"
        autoComplete="new-password"
        error={form.formState.errors.confirmPassword?.message}
        {...form.register("confirmPassword")}
      />
      {formError ? <p className="text-body-sm text-red-500">{formError}</p> : null}
      <Button type="submit" size="lg" disabled={form.formState.isSubmitting}>
        {form.formState.isSubmitting ? "Creating account..." : "Create account"}
      </Button>
      <p className="text-center text-body-sm text-neutral-500">
        Already have an account?{" "}
        <Link href="/login" className="text-primary-500 hover:underline">
          Log in
        </Link>
      </p>
    </form>
  );
}
