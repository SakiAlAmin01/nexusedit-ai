/**
 * Shared API contract types.
 *
 * Mirrors `src/utilities/response_envelope.py` on the backend exactly, so
 * every API response is typed consistently across the frontend regardless
 * of which service module produced it.
 */

export interface ApiSuccessEnvelope<T> {
  success: true;
  data: T;
  meta: Record<string, unknown>;
  timestamp: string;
}

export interface ApiErrorEnvelope {
  success: false;
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
    correlation_id: string | null;
  };
  timestamp: string;
}

export type ApiEnvelope<T> = ApiSuccessEnvelope<T> | ApiErrorEnvelope;

/** UI-level error categories that components branch on for consistent messaging. */
export type ApiErrorCategory = "validation" | "auth" | "quota" | "server" | "network";

export class ApiError extends Error {
  readonly category: ApiErrorCategory;
  readonly code: string;
  readonly details: Record<string, unknown>;
  readonly correlationId: string | null;

  constructor(envelope: ApiErrorEnvelope, category: ApiErrorCategory) {
    super(envelope.error.message);
    this.name = "ApiError";
    this.category = category;
    this.code = envelope.error.code;
    this.details = envelope.error.details;
    this.correlationId = envelope.error.correlation_id;
  }
}
