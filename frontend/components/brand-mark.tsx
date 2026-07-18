import { cn } from "@/utils/cn";

/**
 * The NexusEdit AI brand mark: opposing crop-corner brackets.
 *
 * Per Brand Identity guidelines: reinforces "framing/editing" without
 * illustrating a literal photo, and stays legible at favicon size. Never
 * stretch this mark — it always renders at 1:1 aspect ratio.
 */
export function BrandMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      className={cn("h-6 w-6", className)}
      aria-hidden="true"
    >
      <path
        d="M4 12V6a2 2 0 0 1 2-2h6"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M28 20v6a2 2 0 0 1-2 2h-6"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** Full wordmark lockup: brand mark + "NexusEdit AI" in the display face. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <div className={cn("flex items-center gap-2 text-primary-500", className)}>
      <BrandMark />
      <span className="font-display text-h5 font-semibold text-neutral-500">
        NexusEdit <span className="text-primary-500">AI</span>
      </span>
    </div>
  );
}
