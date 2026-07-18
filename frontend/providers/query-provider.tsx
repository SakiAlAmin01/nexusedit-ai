"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

/**
 * Provides a single TanStack Query client to the whole app.
 *
 * Per the System Architecture Blueprint (Frontend Architecture → State
 * Management), all API-derived data flows through TanStack Query rather
 * than being duplicated into Zustand or component state, giving consistent
 * caching, refetching, and stale-while-revalidate behavior everywhere.
 */
export function QueryProvider({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            retry: 3,
            refetchOnWindowFocus: false,
          },
          mutations: {
            retry: false,
          },
        },
      }),
  );

  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
