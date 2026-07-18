import Link from "next/link";

import { Wordmark } from "@/components/brand-mark";

/**
 * Structural chrome for the authenticated core app (editor, batch, history,
 * billing, workspace settings). Session/role enforcement happens in
 * `middleware.ts` before this layout ever renders, per the Routing spec's
 * Route Guards.
 */
export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen bg-background-app">
      <aside className="hidden w-64 flex-col border-r border-border bg-surface-chrome md:flex">
        <div className="border-b border-border p-6">
          <Wordmark />
        </div>
        <nav className="flex-1 p-4 text-body-base text-neutral-500" aria-label="Dashboard">
          <Link
            href="/dashboard"
            className="block rounded-md px-3 py-2 hover:bg-neutral-100/10 hover:text-primary-500"
          >
            Home
          </Link>
          <Link
            href="/editor"
            className="block rounded-md px-3 py-2 hover:bg-neutral-100/10 hover:text-primary-500"
          >
            Editor
          </Link>
          {/* Batch, billing, and workspace links are added as those
              bounded contexts ship (Phases 4-6). */}
        </nav>
      </aside>
      <main className="flex-1">{children}</main>
    </div>
  );
}
