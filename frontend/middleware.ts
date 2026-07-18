import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

import { REFRESH_TOKEN_COOKIE } from "@/services/auth-cookie";

/**
 * Route guard for authenticated areas.
 *
 * Edge middleware can't verify a JWT signature against the backend's
 * secret without duplicating that secret into the frontend's runtime --
 * a bigger security trade-off than the presence check performed here.
 * This is a coarse gate ("is there any session cookie at all") and
 * intentionally not the full authorization decision; every protected
 * Route Handler and the backend's own `get_current_user` dependency (see
 * backend/src/api/v1/auth/README.md) still do the real signature/role
 * check. This middleware exists purely so an unauthenticated visitor is
 * redirected to `/login` immediately instead of the dashboard shell
 * flashing, then failing every API call.
 */
export function middleware(request: NextRequest) {
  const hasSessionCookie = request.cookies.has(REFRESH_TOKEN_COOKIE);

  if (!hasSessionCookie) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("redirect", request.nextUrl.pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/editor/:path*", "/admin/:path*"],
};
