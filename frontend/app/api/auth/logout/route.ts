import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { REFRESH_TOKEN_COOKIE } from "@/services/auth-cookie";
import { backendFetch } from "@/services/backend-fetch";

/**
 * Logs out: revokes the refresh token server-side (best-effort) and always
 * clears the cookie regardless of whether the backend call succeeds --
 * the user's browser session ends either way; a backend hiccup shouldn't
 * leave them stuck "logged in" client-side with a token that no longer works.
 */
export async function POST() {
  const cookieStore = await cookies();
  const refreshToken = cookieStore.get(REFRESH_TOKEN_COOKIE)?.value;

  if (refreshToken) {
    await backendFetch("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    }).catch(() => {
      // Best-effort: proceed to clear the cookie regardless.
    });
  }

  cookieStore.delete(REFRESH_TOKEN_COOKIE);

  return NextResponse.json({ success: true, data: null, meta: {}, timestamp: new Date().toISOString() });
}
