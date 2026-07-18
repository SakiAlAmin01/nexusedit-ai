"use client";

import { useEffect } from "react";

import { useAuthStore } from "@/features/auth/auth-store";
import { fetchCurrentUser, silentRefresh } from "@/services/auth-service";

/**
 * Restores a session on app load and exposes the current auth state.
 *
 * Since the access token lives only in memory (see `auth-store.ts`), a
 * hard page reload loses it. This hook calls `/api/auth/refresh` once on
 * mount to silently re-establish a session from the httpOnly refresh
 * cookie, if one exists -- the same pattern any session-cookie-backed SPA
 * uses, just with the rotation happening through the BFF hop.
 */
export function useCurrentUser() {
  const { accessToken, user, status, setSession, setStatus } = useAuthStore();

  useEffect(() => {
    if (status !== "idle") return;

    let cancelled = false;
    setStatus("loading");

    (async () => {
      const result = await silentRefresh();
      if (cancelled) return;

      if (!result) {
        setStatus("unauthenticated");
        return;
      }

      try {
        const profile = await fetchCurrentUser(result.accessToken);
        if (!cancelled) setSession(result.accessToken, profile);
      } catch {
        if (!cancelled) setStatus("unauthenticated");
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [status, setSession, setStatus]);

  return { accessToken, user, status, isAuthenticated: status === "authenticated" };
}
