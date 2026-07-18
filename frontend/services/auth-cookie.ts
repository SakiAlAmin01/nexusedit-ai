/**
 * Shared refresh-token cookie configuration.
 *
 * The refresh token never reaches client-side JavaScript -- it's set as an
 * httpOnly cookie by the BFF Route Handlers (`app/api/auth/*`) and read
 * back the same way. The access token, by contrast, lives only in memory
 * client-side (see `features/auth/auth-store.ts`) and is never persisted,
 * per the security posture documented in `frontend/README.md`.
 */

export const REFRESH_TOKEN_COOKIE = "nexusedit_refresh_token";

export const REFRESH_TOKEN_COOKIE_OPTIONS = {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax" as const,
  path: "/",
  // Matches the backend's JWT_REFRESH_TOKEN_EXPIRE_MINUTES default (7 days).
  // If that setting changes, update this too -- see backend/.env.example.
  maxAge: 60 * 60 * 24 * 7,
};
