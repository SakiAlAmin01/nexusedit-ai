import { NextResponse } from "next/server";

import { backendFetch } from "@/services/backend-fetch";

/**
 * Proxies the authenticated-profile lookup. Unlike login/refresh/logout,
 * this route has no cookie involvement -- it just forwards the
 * `Authorization` header the client already holds (the access token lives
 * in memory client-side, per `features/auth/auth-store.ts`) through to the
 * backend and passes the response back unchanged.
 */
export async function GET(request: Request) {
  const authHeader = request.headers.get("authorization");
  if (!authHeader) {
    return NextResponse.json(
      {
        success: false,
        error: { code: "UNAUTHORIZED", message: "Missing access token.", details: {}, correlation_id: null },
        timestamp: new Date().toISOString(),
      },
      { status: 401 },
    );
  }

  const { status, body } = await backendFetch("/auth/me", {
    headers: { Authorization: authHeader },
  });

  return NextResponse.json(body, { status });
}
