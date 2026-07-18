"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { Button } from "@/components/button";
import { useAuthStore } from "@/features/auth/auth-store";
import { useCurrentUser } from "@/hooks/useCurrentUser";
import { logout as logoutRequest } from "@/services/auth-service";

/**
 * Authenticated landing page. Batch processing, billing, and workspace
 * screens ship in upcoming phases; the editor (Phase 3) is live.
 */
export default function DashboardPage() {
  const router = useRouter();
  const { user, status } = useCurrentUser();
  const clear = useAuthStore((s) => s.clear);

  async function handleLogout() {
    await logoutRequest();
    clear();
    router.push("/login");
  }

  if (status === "idle" || status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-body-base text-neutral-500">Loading your account...</p>
      </div>
    );
  }

  if (status === "unauthenticated" || !user) {
    router.replace("/login");
    return null;
  }

  return (
    <div className="p-8">
      <h1 className="font-display text-h3 text-neutral-500">Welcome back, {user.full_name}.</h1>
      <p className="mt-2 text-body-base text-neutral-500">{user.email}</p>
      <div className="mt-6 flex items-center gap-3">
        <Link href="/editor" className="inline-flex">
          <Button>Go to editor</Button>
        </Link>
        <Button variant="outline" onClick={handleLogout}>
          Log out
        </Button>
      </div>
    </div>
  );
}
