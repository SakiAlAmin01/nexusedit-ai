"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchLiveness } from "@/services/health-service";

/**
 * Polls the backend's liveness endpoint and exposes connection status.
 *
 * Short stale time matches the architecture's Cache Strategy for
 * frequently-changing, operationally-relevant data (job status, health).
 */
export function useApiHealth() {
  return useQuery({
    queryKey: ["health", "live"],
    queryFn: fetchLiveness,
    staleTime: 5_000,
    refetchInterval: 15_000,
    retry: 1,
  });
}
