import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { REFRESH_TOKEN_COOKIE, REFRESH_TOKEN_COOKIE_OPTIONS } from "@/services/auth-cookie";
import { backendFetch } from "@/services/backend-fetch";

interface BackendTokenPayload {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

/**
 * Silently refreshes the session using the httpOnly refresh cookie.
 *
 * Called on app load (to restore a session after a hard page refresh,
 * since the access token itself is memory-only and doesn't survive one)
 * and whenever the client's access token expires. The backend rotates the
 * refresh token on every use (see backend/src/api/v1/auth/README.md), so
 * this route must always write back the *new* cookie value, never reuse
 * the old one.
 */
export async function POST() {
  const cookieStore = await cookies();
  const refreshToken = cookieStore.get(REFRESH_TOKEN_COOKIE)?.value;

  if (!refreshToken) {
    return NextResponse.json(
      {
        success: false,
        error: { code: "NO_SESSION", message: "No active session.", details: {}, correlation_id: null },
        timestamp: new Date().toISOString(),
      },
      { status: 401 },
    );
  }

  const { status, body } = await backendFetch<BackendTokenPayload>("/auth/refresh", {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken }),
  });

  if (!body.success) {
    // Refresh token was invalid/expired/already rotated -- the session is
    // truly over, so clear the stale cookie rather than leaving it behind.
    cookieStore.delete(REFRESH_TOKEN_COOKIE);
    return NextResponse.json(body, { status });
  }

  cookieStore.set(REFRESH_TOKEN_COOKIE, body.data.refresh_token, REFRESH_TOKEN_COOKIE_OPTIONS);

  return NextResponse.json(
    {
      success: true,
      data: { access_token: body.data.access_token, token_type: body.data.token_type },
      meta: {},
      timestamp: new Date().toISOString(),
    },
    { status },
  );
}
