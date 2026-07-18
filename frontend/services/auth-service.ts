import { ApiError, type ApiEnvelope } from "@/types/api";
import type { AuthUser } from "@/features/auth/auth-store";

interface LoginResult {
  accessToken: string;
}

async function parseEnvelope<T>(response: Response): Promise<T> {
  const envelope = (await response.json()) as ApiEnvelope<T>;
  if (!envelope.success) {
    const category = response.status === 401 ? "auth" : response.status === 422 ? "validation" : "server";
    throw new ApiError(envelope, category);
  }
  return envelope.data;
}

/** Registers a new account. Does not log the user in -- call `login` afterward. */
export async function register(input: { fullName: string; email: string; password: string }): Promise<void> {
  const response = await fetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ full_name: input.fullName, email: input.email, password: input.password }),
  });
  await parseEnvelope<unknown>(response);
}

/**
 * Logs in. Throws `ApiError` with `code === "MFA_REQUIRED"` if the account
 * has MFA enabled and no code was supplied -- callers should catch that
 * specifically and prompt for a code, then call `login` again with it.
 */
export async function login(input: { email: string; password: string; mfaCode?: string }): Promise<LoginResult> {
  const response = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: input.email, password: input.password, mfa_code: input.mfaCode }),
  });
  const data = await parseEnvelope<{ access_token: string }>(response);
  return { accessToken: data.access_token };
}

/** Silently restores a session from the httpOnly refresh cookie, if one exists. */
export async function silentRefresh(): Promise<LoginResult | null> {
  const response = await fetch("/api/auth/refresh", { method: "POST" });
  if (response.status === 401) {
    return null;
  }
  const data = await parseEnvelope<{ access_token: string }>(response);
  return { accessToken: data.access_token };
}

/** Logs out and clears the server-side session cookie. */
export async function logout(): Promise<void> {
  await fetch("/api/auth/logout", { method: "POST" });
}

/** Fetches the authenticated user's profile using the given access token. */
export async function fetchCurrentUser(accessToken: string): Promise<AuthUser> {
  const response = await fetch("/api/auth/me", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  return parseEnvelope<AuthUser>(response);
}
