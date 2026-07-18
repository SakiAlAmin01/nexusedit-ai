import { apiRequest } from "@/services/api-client";

export interface ImageRecord {
  id: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  status: "pending_upload" | "uploaded" | "processing" | "completed" | "failed";
  created_at: string;
  latest_job_status: "pending" | "running" | "succeeded" | "failed" | null;
  latest_job_error: string | null;
  latest_job_confidence: number | null;
}

export interface ProcessResult {
  job_id: string;
  status: "succeeded" | "failed";
  model_used: string | null;
  confidence: number | null;
  error_message: string | null;
}

const SUPPORTED_CONTENT_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

/** Client-side pre-check mirroring the backend's validation, for instant feedback before any request. */
export function validateFileForUpload(file: File): string | null {
  if (!SUPPORTED_CONTENT_TYPES.includes(file.type)) {
    return "Please choose a JPEG, PNG, or WebP image.";
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return "That file is larger than the 25MB limit.";
  }
  return null;
}

/**
 * Uploads a file end-to-end: requests a presigned URL, PUTs the file
 * directly to object storage, then confirms the upload. Bytes never pass
 * through our own Next.js server, mirroring the backend's design (see
 * `backend/src/api/v1/images/README.md`).
 */
export async function uploadImage(file: File): Promise<ImageRecord> {
  const { image_id, upload_url } = await apiRequest<{
    image_id: string;
    upload_url: string;
    storage_key: string;
    expires_in_seconds: number;
  }>("/images/upload-url", {
    method: "POST",
    body: JSON.stringify({
      filename: file.name,
      content_type: file.type,
      size_bytes: file.size,
    }),
  });

  const putResponse = await fetch(upload_url, {
    method: "PUT",
    headers: { "Content-Type": file.type },
    body: file,
  });
  if (!putResponse.ok) {
    throw new Error("Upload to storage failed. Please try again.");
  }

  await apiRequest<void>(`/images/${image_id}/confirm-upload`, { method: "POST" });

  return fetchImage(image_id);
}

/** Runs an AI task against an uploaded image. */
export function processImage(imageId: string, taskType: string): Promise<ProcessResult> {
  return apiRequest<ProcessResult>(`/images/${imageId}/process`, {
    method: "POST",
    body: JSON.stringify({ task_type: taskType }),
  });
}

/** Lists the caller's uploaded images, most recent first. */
export function listImages(): Promise<ImageRecord[]> {
  return apiRequest<ImageRecord[]>("/images");
}

/** Fetches a single image and its latest processing status. */
export function fetchImage(imageId: string): Promise<ImageRecord> {
  return apiRequest<ImageRecord>(`/images/${imageId}`);
}

/** Gets a presigned download URL for the original or processed variant. */
export function getDownloadUrl(
  imageId: string,
  variant: "original" | "processed" = "original",
): Promise<{ download_url: string; expires_in_seconds: number }> {
  return apiRequest(`/images/${imageId}/download-url?variant=${variant}`);
}
