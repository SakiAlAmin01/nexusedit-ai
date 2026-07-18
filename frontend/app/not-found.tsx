import Link from "next/link";

import { buttonVariants } from "@/components/button";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background-app px-4 text-center">
      <p className="text-caption uppercase tracking-wide text-neutral-500">404</p>
      <h1 className="font-display text-h2 text-neutral-500">That page doesn&apos;t exist.</h1>
      <p className="max-w-sm text-body-base text-neutral-500">
        The link may be outdated, or the page may have moved.
      </p>
      <Link href="/" className={buttonVariants({ variant: "primary" })}>
        Back to home
      </Link>
    </div>
  );
}
