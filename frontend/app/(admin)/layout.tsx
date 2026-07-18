/**
 * Structural chrome for the internal admin console. Per the Routing spec's
 * Role-Based Routes, access control (session + role claim check) is
 * enforced in Next.js middleware before this layout renders, not merely
 * hidden in the UI here.
 */
export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-background-app">
      <header className="border-b border-border bg-surface-chrome px-6 py-4">
        <span className="text-body-base font-medium text-neutral-500">
          NexusEdit AI — Admin Console
        </span>
      </header>
      <main className="p-6">{children}</main>
    </div>
  );
}
