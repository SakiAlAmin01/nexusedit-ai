"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  fetchImage,
  getDownloadUrl,
  listImages,
  processImage,
  uploadImage,
} from "@/services/image-service";

const IMAGES_QUERY_KEY = ["images"] as const;

/** Lists the caller's images. Polls while any image is still processing. */
export function useImages() {
  return useQuery({
    queryKey: IMAGES_QUERY_KEY,
    queryFn: listImages,
    refetchInterval: (query) => {
      const data = query.state.data;
      const anyProcessing = data?.some((img) => img.status === "processing");
      return anyProcessing ? 2000 : false;
    },
  });
}

/** Fetches a single image, polling while it's still processing. */
export function useImage(imageId: string | null) {
  return useQuery({
    queryKey: ["images", imageId],
    queryFn: () => fetchImage(imageId as string),
    enabled: imageId !== null,
    refetchInterval: (query) => (query.state.data?.status === "processing" ? 1500 : false),
  });
}

/** Uploads a new image and invalidates the image list on success. */
export function useUploadImage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: uploadImage,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: IMAGES_QUERY_KEY });
    },
  });
}

/** Triggers AI processing on an image and invalidates its cached state on success. */
export function useProcessImage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ imageId, taskType }: { imageId: string; taskType: string }) =>
      processImage(imageId, taskType),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: IMAGES_QUERY_KEY });
      queryClient.invalidateQueries({ queryKey: ["images", variables.imageId] });
    },
  });
}

/** Fetches a fresh presigned download URL on demand (not cached -- URLs expire). */
export function useDownloadUrl() {
  return useMutation({
    mutationFn: ({ imageId, variant }: { imageId: string; variant: "original" | "processed" }) =>
      getDownloadUrl(imageId, variant),
  });
}
