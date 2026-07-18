"use client";

import { ImageCard } from "@/features/editor/image-card";
import { UploadDropzone } from "@/features/editor/upload-dropzone";
import { useImages, useUploadImage } from "@/hooks/useImages";

export default function EditorPage() {
  const { data: images, isLoading, isError } = useImages();
  const upload = useUploadImage();

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="font-display text-h3 text-neutral-500">Editor</h1>
        <p className="mt-1 text-body-base text-neutral-500">
          Upload a photo, then choose what to run on it.
        </p>
      </div>

      <UploadDropzone onFileSelected={(file) => upload.mutate(file)} isUploading={upload.isPending} />
      {upload.isError ? (
        <p className="mt-2 text-body-sm text-red-500">
          {upload.error instanceof Error ? upload.error.message : "Upload failed. Please try again."}
        </p>
      ) : null}

      <div className="mt-10">
        <h2 className="font-display text-h5 text-neutral-500">Your images</h2>

        {isLoading ? (
          <p className="mt-4 text-body-base text-neutral-500">Loading...</p>
        ) : isError ? (
          <p className="mt-4 text-body-base text-red-500">Couldn&apos;t load your images. Please refresh.</p>
        ) : images && images.length > 0 ? (
          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {images.map((image) => (
              <ImageCard key={image.id} image={image} />
            ))}
          </div>
        ) : (
          <p className="mt-4 text-body-base text-neutral-500">
            No images yet -- upload one above to get started.
          </p>
        )}
      </div>
    </div>
  );
}
