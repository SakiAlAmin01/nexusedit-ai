"use client";

import { useApiHealth } from "@/hooks/useApiHealth";
import { cn } from "@/utils/cn";

/**
 * Shows whether the Core API is reachable, proving the frontend-to-backend
 * vertical slice works end to end. Speaks in the interface's voice per the
 * writing guidelines: states what is true, not a vague spinner.
 */
export function ApiStatusBadge() {
  const { isLoading, isError } = useApiHealth();

  const state = isLoading ? "checking" : isError ? "offline" : "online";

  const styles: Record<typeof state, string> = {
    checking: "bg-neutral-100/10 text-neutral-500",
    offline: "bg-red-500/10 text-red-400",
    online: "bg-secondary-500/10 text-secondary-500",
  };

  const label: Record<typeof state, string> = {
    checking: "Checking API…",
    offline: "API unreachable",
    online: "API online",
  };

  return (
    <div
      className={cn(
        "inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-caption",
        styles[state],
      )}
    >
      <span
        className={cn("h-1.5 w-1.5 rounded-full", {
          "bg-neutral-500": state === "checking",
          "bg-red-400": state === "offline",
          "bg-secondary-500": state === "online",
        })}
      />
      {label[state]}
    </div>
  );
}
