# Frontend — Next.js Application

## Module Purpose

The customer-facing web application: marketing site, authentication flows,
the image editing workspace, batch processing UI, billing, and admin
console, all served from one Next.js 15 App Router project.

## Responsibilities

- Render every user-facing surface listed in the PRD's feature set.
- Own client-side state (UI state via Zustand where needed, server state
  exclusively via TanStack Query — never both for the same data).
- Talk to the Core API exclusively through `services/` — no component ever
  calls `fetch` directly.
- Implement the exact design system specified in the UI/UX Design
  Blueprint (colors, type scale, spacing, motion) via Tailwind tokens in
  `tailwind.config.ts` and `app/globals.css`.

## Internal Architecture

```
app/            Next.js App Router routes, grouped by access level:
                (public)   — marketing, SSR, no auth
                (auth)     — login/register/reset, centered card shell
                (dashboard)— authenticated core app
                (admin)    — role-gated internal console
                api/       — BFF Route Handlers (server-side only; sets/reads the httpOnly refresh cookie, proxies to the backend)
features/       Feature modules (editor, batch, billing, workspace, auth) — colocate a feature's components/hooks/state here as it's built
components/     Shared, dumb, reusable UI primitives (Button, etc.)
shared/         Cross-feature shared logic that isn't a generic UI primitive
hooks/          Reusable React hooks (e.g., useApiHealth)
context/        React Context providers for cross-cutting client state (e.g., theme)
layouts/        Larger structural layout components, if needed beyond app/*/layout.tsx
providers/      App-wide providers (TanStack Query client, etc.)
services/       All HTTP calls to the Core API — the only layer that knows the API's URL/shape
utils/          Small stateless helpers (e.g., `cn` class merger)
types/          Shared TypeScript types, especially the API response envelope contract
constants/      App-wide constants (routes, feature flags, etc.)
```

## Dependencies

Next.js 15, React 18, TanStack Query (server state), Zustand (client UI
state, introduced as needed), Zod + React Hook Form (forms, introduced with
the first real form in Phase 2's login/register UI), Tailwind CSS, Framer
Motion, Recharts. Full list in `package.json`.

## Configuration

`NEXT_PUBLIC_API_BASE_URL` — the Core API's base URL. See `.env.example`.
Any config a component needs at runtime must be `NEXT_PUBLIC_`-prefixed and
read through `process.env` at the point of use (Next.js inlines these at
build time) — never introduce a separate untyped config layer.

## Public APIs

N/A — this is a UI application, not a service other systems call into.

## Internal Workflow

Every screen: a route under `app/` renders a feature component from
`features/`, which reads server state via a hook in `hooks/` (backed by a
`services/` module) and/or client state via `context/`/Zustand, and is
styled exclusively with Tailwind utility classes using the design tokens —
never inline hex colors or magic pixel values; add a token to
`tailwind.config.ts` if the design system doesn't yet have what you need,
rather than reaching for an arbitrary value.

## Security Considerations

- **Auth tokens**: the access token lives only in memory (`features/auth/auth-store.ts`, a Zustand store never wired to `persist`) and is lost on a hard reload by design; `hooks/useCurrentUser.ts` silently restores it via `/api/auth/refresh`. The refresh token is set as an httpOnly, `SameSite=Lax` cookie by the BFF Route Handlers under `app/api/auth/*` and never reaches client-side JavaScript at all — see `services/backend-fetch.ts` and `services/auth-cookie.ts`. Neither token is ever written to `localStorage`/`sessionStorage`.
- **Route protection**: `middleware.ts` redirects unauthenticated visitors away from `/dashboard` and `/admin` based on the refresh-token cookie's mere presence — this is a UX-layer gate, not the real authorization check (edge middleware can't verify a JWT signature without duplicating the backend's signing secret into the frontend runtime). The backend's `get_current_user` dependency is the actual security boundary; middleware just avoids a flash-then-fail experience for obviously-logged-out visitors.
- All user-generated content (filenames, workspace names, etc.) must be
  rendered as text, never `dangerouslySetInnerHTML`, unless explicitly
  sanitized first.

## Performance Considerations

- `next/font` (already used for Inter/Inter Tight) self-hosts and
  subsets fonts automatically — don't add a `<link>` to Google Fonts directly.
- Images should use `next/image` once real product imagery exists (Phase 3) for automatic format/size optimization.
- TanStack Query's default `staleTime`/`refetchOnWindowFocus` settings
  (`providers/query-provider.tsx`) avoid redundant refetches — override
  per-query only when a screen genuinely needs tighter freshness (as
  `useApiHealth` does).

## Common Errors & Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| "API unreachable" badge on the landing page | Backend not running, or `NEXT_PUBLIC_API_BASE_URL` wrong | Confirm `docker compose ps` shows `backend` healthy; check `.env.local` |
| Tailwind classes not applying | New file path not covered by `content` globs in `tailwind.config.ts` | Add the new directory to the `content` array |
| Type errors after adding a new path alias | `tsconfig.json` paths not matching the new folder | Add the alias to `compilerOptions.paths` |

## Maintenance Guide

Adding a new feature module: create `features/<name>/`, its API calls in
`services/<name>-service.ts`, its types in `types/`, and route(s) under the
appropriate `app/` route group. Follow `features/editor` (or whichever
ships first) as the reference pattern once it exists.

## Future Extension Points

- Vitest component tests, starting with Phase 2's login/register forms.
- Storybook or equivalent for the component library, once `components/` has enough shared primitives to warrant it.
- i18n, if/when the PRD calls for multi-locale support (not currently scoped).
