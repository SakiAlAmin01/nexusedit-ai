"use client";

import { useCallback, useRef, useState } from "react";

import { validateFileForUpload } from "@/services/image-service";
import { cn } from "@/utils/cn";

interface UploadDropzoneProps {
  onFileSelected: (file: File) => void;
  isUploading: boolean;
}

/**
 * Drag-and-drop upload zone with a click-to-browse fallback.
 *
 * Validates client-side before ever calling the API, so an unsupported
 * file type or oversized file gets instant feedback instead of a
 * round-trip failure.
 */
export function UploadDropzone({ onFileSelected, isUploading }: UploadDropzoneProps) {
  const [isDraggingOver, setIsDraggingOver] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFile = useCallback(
    (file: File) => {
      const validationError = validateFileForUpload(file);
      if (validationError) {
        setError(validationError);
        return;
      }
      setError(null);
      onFileSelected(file);
    },
    [onFileSelected],
  );

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDraggingOver(true);
        }}
        onDragLeave={() => setIsDraggingOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDraggingOver(false);
          const file = e.dataTransfer.files[0];
          if (file) handleFile(file);
        }}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed p-12 text-center transition-colors",
          isDraggingOver ? "border-primary-500 bg-primary-100/10" : "border-border hover:border-primary-500/50",
          isUploading && "pointer-events-none opacity-60",
        )}
      >
        <p className="text-body-lg font-medium text-neutral-500">
          {isUploading ? "Uploading..." : "Drop an image here, or click to browse"}
        </p>
        <p className="mt-1 text-body-sm text-neutral-500">JPEG, PNG, or WebP -- up to 25MB</p>
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFile(file);
            e.target.value = "";
          }}
        />
      </div>
      {error ? <p className="mt-2 text-body-sm text-red-500">{error}</p> : null}
    </div>
  );
}
