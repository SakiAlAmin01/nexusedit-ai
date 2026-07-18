import { ApiError, type ApiEnvelope, type ApiErrorCategory } from "@/types/api";
import { useAuthStore } from "@/features/auth/auth-store";
import { silentRefresh } from "@/services/auth-service";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

function categorizeStatus(status: number): ApiErrorCategory {
  if (status === 401 || status === 403) return "auth";
  if (status === 422) return "validation";
  if (status === 429) return "quota";
  if (status >= 500) return "server";
  return "server";
}

async function performRequest<T>(path: string, init: RequestInit | undefined, accessToken: string | null) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...init?.headers,
    },
  });
  const envelope = (await response.json()) as ApiEnvelope<T>;
  return { response, envelope };
}

/**
 * Thin, typed HTTP client used by every module under `services/`.
 *
 * Per the System Architecture Blueprint (Frontend Architecture → API Layer),
 * features never call `fetch` directly — everything routes through here so
 * error-envelope normalization, base URL, and default headers live in one
 * place.
 *
 * Automatically attaches the current access token (from the in-memory auth
 * store — see `features/auth/auth-store.ts`) if one is present, and
 * transparently retries once via silent refresh on a 401, so callers never
 * need to think about token expiry themselves.
 *
 * @param path - Path relative to the API base URL, e.g. "/images".
 * @param init - Standard fetch options.
 * @returns The parsed `data` payload from a successful response envelope.
 * @throws {ApiError} If the server returns a non-success envelope (after
 *   the one retry-on-401 attempt), or a network-level Error if the request
 *   fails before reaching the server.
 */
export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  let accessToken = useAuthStore.getState().accessToken;
  let response: Response;
  let envelope: ApiEnvelope<T>;

  try {
    ({ response, envelope } = await performRequest<T>(path, init, accessToken));
  } catch {
    throw new Error(`Network error while calling ${path}. Is the API server running?`);
  }

  if (!envelope.success && response.status === 401 && accessToken) {
    // The access token may have simply expired mid-session; try one
    // silent refresh (via the httpOnly cookie) and retry exactly once
    // before giving up and surfacing the error to the caller.
    const refreshed = await silentRefresh();
    if (refreshed) {
      useAuthStore.getState().setAccessToken(refreshed.accessToken);
      accessToken = refreshed.accessToken;
      try {
        ({ response, envelope } = await performRequest<T>(path, init, accessToken));
      } catch {
        throw new Error(`Network error while calling ${path}. Is the API server running?`);
      }
    }
  }

  if (!envelope.success) {
    throw new ApiError(envelope, categorizeStatus(response.status));
  }

  return envelope.data;
}
