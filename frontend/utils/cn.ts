import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Merges Tailwind class names, resolving conflicts (e.g., two padding
 * utilities) in favor of the later one. Used by every styled component so
 * consumers can override styles via a `className` prop safely.
 *
 * @param inputs - Any mix of strings, conditionals, or arrays of class names.
 * @returns A single, de-duplicated class name string.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
