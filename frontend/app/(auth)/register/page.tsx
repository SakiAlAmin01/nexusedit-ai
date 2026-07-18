import type { Metadata } from "next";

import { RegisterForm } from "@/features/auth/register-form";

export const metadata: Metadata = { title: "Sign up — NexusEdit AI" };

export default function RegisterPage() {
  return <RegisterForm />;
}
