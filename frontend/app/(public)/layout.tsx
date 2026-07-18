import Link from "next/link";

import { buttonVariants } from "@/components/button";
import { Wordmark } from "@/components/brand-mark";

/**
 * Structural chrome for all public (unauthenticated) routes: marketing
 * pages, pricing, auth entry points. Server-rendered for SEO per the
 * Routing spec's Public Routes handling.
 */
export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-border">
        <div className="mx-auto flex max-w-desktop items-center justify-between px-4 py-4 sm:px-6 lg:px-8">
          <Link href="/" aria-label="NexusEdit AI home">
            <Wordmark />
          </Link>
          <nav className="hidden items-center gap-8 md:flex" aria-label="Primary">
            <Link href="/pricing" className="text-body-base text-neutral-500 hover:text-primary-500">
              Pricing
            </Link>
            <Link href="/login" className="text-body-base text-neutral-500 hover:text-primary-500">
              Log in
            </Link>
          </nav>
          <Link href="/register" className={buttonVariants({ size: "sm" })}>
            Start free
          </Link>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-border">
        <div className="mx-auto max-w-desktop px-4 py-8 text-body-sm text-neutral-500 sm:px-6 lg:px-8">
          © {new Date().getFullYear()} NexusEdit AI. All rights reserved.
        </div>
      </footer>
    </div>
  );
}
