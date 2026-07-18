import { apiRequest } from "@/services/api-client";

export interface LivenessStatus {
  status: "alive";
}

export interface ReadinessStatus {
  status: "ready";
  checks: {
    database: boolean;
    redis: boolean;
  };
}

/** Fetches the API's liveness status. */
export function fetchLiveness(): Promise<LivenessStatus> {
  return apiRequest<LivenessStatus>("/health/live");
}

/** Fetches the API's readiness status, including downstream dependency checks. */
export function fetchReadiness(): Promise<ReadinessStatus> {
  return apiRequest<ReadinessStatus>("/health/ready");
}
