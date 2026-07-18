import type { ApiEnvelope } from "@/types/api";

// Server-only: the internal URL the frontend container uses to reach the
// backend directly (e.g. the Docker Compose service name), separate from
// NEXT_PUBLIC_API_BASE_URL which is what the *browser* uses. They're the
// same in simple deployments but diverge in Docker/Kubernetes networking --
// see docker-compose.yml's frontend service and .env.example.
const INTERNAL_API_BASE_URL =
  process.env.API_INTERNAL_BASE_URL ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

/**
 * Calls the backend Core API from a Route Handler (server-side only).
 *
 * Unlike `services/api-client.ts` (browser -> backend directly, for
 * non-sensitive reads like the health check), this is browser -> Next.js
 * Route Handler -> backend -- the BFF hop that lets a Route Handler set an
 * httpOnly cookie or attach a token the browser must never see directly.
 *
 * @param path - Path relative to the API base URL, e.g. "/auth/login".
 * @param init - Standard fetch options.
 * @returns The raw fetch Response, plus the parsed envelope body.
 */
export async function backendFetch<T>(
  path: string,
  init?: RequestInit,
): Promise<{ status: number; body: ApiEnvelope<T> }> {
  const response = await fetch(`${INTERNAL_API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
    cache: "no-store",
  });

  const body = (await response.json()) as ApiEnvelope<T>;
  return { status: response.status, body };
}
