"use client";

import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/button";
import { TaskSelector } from "@/features/editor/task-selector";
import { useProcessImage } from "@/hooks/useImages";
import type { ImageRecord } from "@/services/image-service";
import { cn } from "@/utils/cn";

const STATUS_STYLES: Record<ImageRecord["status"], string> = {
  pending_upload: "bg-neutral-100/10 text-neutral-500",
  uploaded: "bg-secondary-100/40 text-secondary-500",
  processing: "bg-primary-100/40 text-primary-500",
  completed: "bg-secondary-500/10 text-secondary-500",
  failed: "bg-red-500/10 text-red-400",
};

const STATUS_LABELS: Record<ImageRecord["status"], string> = {
  pending_upload: "Uploading...",
  uploaded: "Ready",
  processing: "Processing...",
  completed: "Done",
  failed: "Failed",
};

export function ImageCard({ image }: { image: ImageRecord }) {
  const [taskType, setTaskType] = useState("background_removal");
  const processImage = useProcessImage();

  const canProcess = image.status === "uploaded" || image.status === "completed" || image.status === "failed";

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border bg-surface-chrome p-4 shadow-raised">
      <div className="flex items-start justify-between gap-2">
        <p className="truncate text-body-base font-medium text-neutral-500" title={image.original_filename}>
          {image.original_filename}
        </p>
        <span className={cn("shrink-0 rounded-full px-2.5 py-1 text-caption", STATUS_STYLES[image.status])}>
          {STATUS_LABELS[image.status]}
        </span>
      </div>

      <p className="text-body-sm text-neutral-500">{(image.size_bytes / 1024 / 1024).toFixed(1)} MB</p>

      {image.status === "completed" && image.latest_job_confidence !== null && image.latest_job_confidence < 0.5 ? (
        <p className="text-body-sm text-amber-500">Low-confidence result</p>
      ) : null}

      {image.latest_job_error ? <p className="text-body-sm text-red-500">{image.latest_job_error}</p> : null}

      <div className="mt-auto flex items-center gap-2">
        <TaskSelector value={taskType} onChange={setTaskType} disabled={!canProcess || processImage.isPending} />
        <Button
          size="sm"
          disabled={!canProcess || processImage.isPending}
          onClick={() => processImage.mutate({ imageId: image.id, taskType })}
        >
          {processImage.isPending ? "Starting..." : "Run"}
        </Button>
      </div>

      <Link href={`/editor/${image.id}`} className="text-body-sm text-primary-500 hover:underline">
        View details
      </Link>
    </div>
  );
}
