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
 * Proxies login to the backend, then strips the refresh token out of the
 * response body and stores it as an httpOnly cookie instead -- the whole
 * point of the BFF hop. The browser only ever sees the access token.
 */
export async function POST(request: Request) {
  const payload = await request.json();
  const { status, body } = await backendFetch<BackendTokenPayload>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });

  if (!body.success) {
    // Includes the MFA_REQUIRED case -- the client checks `error.code` to
    // decide whether to prompt for an MFA code and resubmit.
    return NextResponse.json(body, { status });
  }

  const cookieStore = await cookies();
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
