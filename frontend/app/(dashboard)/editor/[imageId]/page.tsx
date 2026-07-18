"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/button";
import { useDownloadUrl, useImage } from "@/hooks/useImages";
import { getDownloadUrl } from "@/services/image-service";

const LOW_CONFIDENCE_THRESHOLD = 0.5;

export default function ImageDetailPage() {
  const params = useParams<{ imageId: string }>();
  const { data: image, isLoading } = useImage(params.imageId ?? null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const downloadUrl = useDownloadUrl();

  useEffect(() => {
    if (!image) return;
    const variant = image.status === "completed" ? "processed" : "original";
    getDownloadUrl(image.id, variant)
      .then((result) => setPreviewUrl(result.download_url))
      .catch(() => setPreviewUrl(null));
  }, [image]);

  if (isLoading || !image) {
    return <div className="p-8 text-body-base text-neutral-500">Loading...</div>;
  }

  const confidence = image.latest_job_confidence;
  const showLowConfidenceWarning = confidence !== null && confidence < LOW_CONFIDENCE_THRESHOLD;

  return (
    <div className="p-8">
      <h1 className="font-display text-h4 text-neutral-500">{image.original_filename}</h1>

      <div className="mt-6 grid gap-8 lg:grid-cols-[2fr_1fr]">
        <div className="overflow-hidden rounded-lg border border-border bg-neutral-50">
          {previewUrl ? (
            // eslint-disable-next-line @next/next/no-img-element -- presigned URL, not an optimizable static asset
            <img src={previewUrl} alt={image.original_filename} className="h-full w-full object-contain" />
          ) : (
            <div className="flex h-96 items-center justify-center text-body-sm text-neutral-500">
              Preview unavailable
            </div>
          )}
        </div>

        <div className="flex flex-col gap-4">
          <div>
            <p className="text-caption uppercase tracking-wide text-neutral-500">Status</p>
            <p className="text-body-base text-neutral-500">{image.status}</p>
          </div>

          {image.latest_job_status ? (
            <div>
              <p className="text-caption uppercase tracking-wide text-neutral-500">Last job</p>
              <p className="text-body-base text-neutral-500">{image.latest_job_status}</p>
              {image.latest_job_error ? (
                <p className="text-body-sm text-red-500">{image.latest_job_error}</p>
              ) : null}
            </div>
          ) : null}

          {/* A "succeeded" job can still have near-zero confidence if the AI
              Orchestrator's circuit breaker fell back to a degraded-mode
              responder (see backend/src/api/v1/images/README.md's Security
              Considerations) -- status alone doesn't tell the whole story,
              so this is surfaced explicitly rather than only shown as "Done." */}
          {showLowConfidenceWarning ? (
            <div className="rounded-md border border-amber-500/30 bg-amber-500/10 p-3">
              <p className="text-body-sm text-amber-500">
                This result has low confidence and may not reflect real processing — the AI
                service may have been temporarily unavailable.
              </p>
            </div>
          ) : null}

          <div className="flex flex-col gap-2">
            <Button
              variant="outline"
              disabled={downloadUrl.isPending}
              onClick={async () => {
                const result = await getDownloadUrl(image.id, "original");
                window.open(result.download_url, "_blank");
              }}
            >
              Download original
            </Button>
            {image.status === "completed" ? (
              <Button
                disabled={downloadUrl.isPending}
                onClick={async () => {
                  const result = await getDownloadUrl(image.id, "processed");
                  window.open(result.download_url, "_blank");
                }}
              >
                Download result
              </Button>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}
