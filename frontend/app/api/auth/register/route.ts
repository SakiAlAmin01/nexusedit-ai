import { NextResponse } from "next/server";

import { backendFetch } from "@/services/backend-fetch";

/**
 * Proxies registration to the backend. No auto-login: per the backend's
 * design, a new account still goes through the normal login flow
 * afterward, so this route has no cookie side effects.
 */
export async function POST(request: Request) {
  const payload = await request.json();
  const { status, body } = await backendFetch("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });

  return NextResponse.json(body, { status });
}
