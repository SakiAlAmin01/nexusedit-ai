import { type ButtonHTMLAttributes, forwardRef } from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/utils/cn";

// Padding/sizing follows the blueprint's Padding Rules (min 12px/16px
// internal padding to keep touch targets >=44px) and Radius System (radius.md
// for standard buttons).
export const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-md text-body-base font-medium transition-colors focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-primary-500 text-white hover:bg-primary-600",
        secondary: "bg-secondary-500 text-white hover:opacity-90",
        generative: "bg-accent-generative text-white hover:opacity-90",
        ghost: "bg-transparent text-neutral-500 hover:bg-neutral-100/10",
        outline: "border border-border bg-transparent hover:bg-neutral-100/5",
      },
      size: {
        sm: "h-9 px-3",
        md: "h-11 px-4",
        lg: "h-12 px-6 text-body-lg",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

/**
 * Primary interactive control used across the app.
 *
 * Per the Component Library spec, every primary action (Remove Background,
 * Generate, Export) uses the `primary` variant; the `generative` variant is
 * reserved exclusively for AI-generative actions so users learn to
 * associate that hue with "the AI is creating."
 */
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => {
    return (
      <button ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...props} />
    );
  },
);

Button.displayName = "Button";
