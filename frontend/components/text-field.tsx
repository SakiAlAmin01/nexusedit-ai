import { forwardRef, type InputHTMLAttributes } from "react";

import { cn } from "@/utils/cn";

export interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

/**
 * Labeled text input with inline validation messaging.
 *
 * Padding and radius follow the Component Library spec (radius.md, 44px+
 * touch target height); the error state uses the same red used elsewhere
 * for destructive/error states, kept out of the primary palette per the
 * "one accent color used sparingly" brand guideline.
 */
export const TextField = forwardRef<HTMLInputElement, TextFieldProps>(
  ({ label, error, id, className, ...props }, ref) => {
    const inputId = id ?? label.toLowerCase().replace(/\s+/g, "-");

    return (
      <div className="flex flex-col gap-1.5">
        <label htmlFor={inputId} className="text-body-sm font-medium text-neutral-500">
          {label}
        </label>
        <input
          ref={ref}
          id={inputId}
          className={cn(
            "h-11 rounded-md border bg-transparent px-3 text-body-base text-neutral-500",
            "placeholder:text-neutral-300 focus-visible:outline-none",
            error ? "border-red-500" : "border-border focus-visible:border-primary-500",
            className,
          )}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${inputId}-error` : undefined}
          {...props}
        />
        {error ? (
          <p id={`${inputId}-error`} className="text-body-sm text-red-500">
            {error}
          </p>
        ) : null}
      </div>
    );
  },
);

TextField.displayName = "TextField";
