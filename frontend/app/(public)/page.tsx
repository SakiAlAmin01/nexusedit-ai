import Link from "next/link";

import { ApiStatusBadge } from "@/components/api-status-badge";
import { buttonVariants } from "@/components/button";

/**
 * Marketing landing page.
 *
 * Design intent (per UI/UX Blueprint, Design Philosophy): the interface
 * should make "studio-quality background removal in seconds" feel true
 * within ten seconds of landing here. The hero leads with a before/after
 * demonstration rather than an abstract headline-plus-stats block, since
 * the product's whole value proposition is visual, not numeric.
 */
export default function LandingPage() {
  return (
    <>
      <section className="mx-auto max-w-desktop px-4 pb-20 pt-16 sm:px-6 lg:px-8 lg:pt-24">
        <div className="grid gap-12 lg:grid-cols-2 lg:items-center lg:gap-16">
          <div>
            <p className="text-caption uppercase tracking-wide text-secondary-500">
              Background removal, reimagined
            </p>
            <h1 className="mt-3 font-display text-h1 text-neutral-500">
              Cut the background.
              <br />
              Keep the control.
            </h1>
            <p className="mt-6 max-w-md text-body-lg text-neutral-500">
              Drop in a photo, get a studio-clean cutout in under three seconds — then
              refine every hair strand and shadow by hand if you need to. The AI does
              the work; you keep the final say.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link href="/register" className={buttonVariants({ size: "lg" })}>
                Start free
              </Link>
              <Link
                href="/pricing"
                className={buttonVariants({ variant: "outline", size: "lg" })}
              >
                See pricing
              </Link>
            </div>
            <div className="mt-8">
              <ApiStatusBadge />
            </div>
          </div>

          <BeforeAfterShowcase />
        </div>
      </section>

      <section className="border-t border-border bg-surface-chrome/40">
        <div className="mx-auto max-w-desktop px-4 py-16 sm:px-6 lg:px-8">
          <h2 className="font-display text-h3 text-neutral-500">
            One workflow. No app-switching.
          </h2>
          <div className="mt-10 grid gap-8 sm:grid-cols-3">
            <WorkflowStep
              title="Remove"
              description="Subject detection and edge refinement run automatically the moment you upload."
            />
            <WorkflowStep
              title="Generate"
              description="Swap in a new background from a text prompt, with every generation checked before it renders."
            />
            <WorkflowStep
              title="Export"
              description="Batch hundreds of images at once, or export a single file — same canvas, same tools."
            />
          </div>
        </div>
      </section>
    </>
  );
}

/**
 * Abstract layered-shape visual representing segmentation → matte →
 * composite, per the blueprint's AI Workflow Illustration style: shapes,
 * not real photos, so no misleading quality bar is implied and no
 * copyrighted or identifiable imagery is used.
 */
function BeforeAfterShowcase() {
  return (
    <div className="relative aspect-square w-full max-w-md justify-self-center rounded-xl border border-border bg-neutral-50 p-8 shadow-modal">
      <div
        className="absolute inset-8 rounded-lg"
        style={{
          backgroundImage:
            "linear-gradient(45deg, var(--color-neutral-100) 25%, transparent 25%), linear-gradient(-45deg, var(--color-neutral-100) 25%, transparent 25%), linear-gradient(45deg, transparent 75%, var(--color-neutral-100) 75%), linear-gradient(-45deg, transparent 75%, var(--color-neutral-100) 75%)",
          backgroundSize: "16px 16px",
          backgroundPosition: "0 0, 0 8px, 8px -8px, -8px 0px",
        }}
      >
        <svg viewBox="0 0 200 200" className="h-full w-full" aria-hidden="true">
          <ellipse cx="100" cy="150" rx="55" ry="14" fill="var(--color-neutral-300)" opacity="0.4" />
          <path
            d="M100 40 C 65 40 50 75 55 105 C 58 125 70 140 100 145 C 130 140 142 125 145 105 C 150 75 135 40 100 40 Z"
            fill="var(--color-primary-500)"
            opacity="0.85"
          />
          <circle cx="80" cy="90" r="6" fill="var(--color-neutral-0)" opacity="0.6" />
          <circle cx="120" cy="90" r="6" fill="var(--color-neutral-0)" opacity="0.6" />
        </svg>
      </div>
      <span className="absolute -bottom-3 left-1/2 -translate-x-1/2 rounded-full border border-border bg-surface-chrome px-3 py-1 text-caption text-secondary-500 shadow-raised">
        Background removed
      </span>
    </div>
  );
}

function WorkflowStep({ title, description }: { title: string; description: string }) {
  return (
    <div>
      <h3 className="font-display text-h5 text-primary-500">{title}</h3>
      <p className="mt-2 text-body-base text-neutral-500">{description}</p>
    </div>
  );
}
