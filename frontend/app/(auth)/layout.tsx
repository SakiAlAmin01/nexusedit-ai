import { Wordmark } from "@/components/brand-mark";

/**
 * Structural chrome for authentication routes (login, register, password
 * reset, MFA). Login/register forms themselves belong to the auth feature
 * module (`features/auth/`) and are built in the Identity & Access phase.
 */
export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background-app px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex justify-center">
          <Wordmark />
        </div>
        <div className="rounded-lg border border-border bg-surface-chrome p-8 shadow-raised">
          {children}
        </div>
      </div>
    </div>
  );
}
