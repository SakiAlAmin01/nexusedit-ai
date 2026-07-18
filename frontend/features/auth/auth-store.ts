import { create } from "zustand";

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_email_verified: boolean;
  mfa_enabled: boolean;
}

interface AuthState {
  accessToken: string | null;
  user: AuthUser | null;
  status: "idle" | "loading" | "authenticated" | "unauthenticated";
  setSession: (accessToken: string, user: AuthUser) => void;
  setAccessToken: (accessToken: string) => void;
  setStatus: (status: AuthState["status"]) => void;
  clear: () => void;
}

/**
 * Holds the current session in memory only -- deliberately not persisted
 * to localStorage/sessionStorage (see frontend/README.md's Security
 * Considerations). A hard page reload loses this state by design; the app
 * shell calls `/api/auth/refresh` on load to silently restore a session
 * from the httpOnly refresh cookie instead (see `useCurrentUser`).
 */
export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  status: "idle",
  setSession: (accessToken, user) => set({ accessToken, user, status: "authenticated" }),
  setAccessToken: (accessToken) => set({ accessToken }),
  setStatus: (status) => set({ status }),
  clear: () => set({ accessToken: null, user: null, status: "unauthenticated" }),
}));
