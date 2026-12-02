# Middleware & Runtime `AUTH_MODE` Finding

## Root Cause of Previous Failure

`apps/web/src/shared/auth-mode.ts` previously read `process.env.NEXT_PUBLIC_AUTH_MODE`. Next.js inlines `NEXT_PUBLIC_*` variables into both server and client bundles at build time, so `AUTH_MODE` could not be switched at runtime without rebuilding.

## Fix

1. `apps/web/src/shared/auth-mode.ts` now reads `process.env.AUTH_MODE` at runtime (defaulting to `"kinde"`).
2. Server entrypoints (`src/middleware.ts`, `src/app/layout.tsx`, `src/app/page.tsx`, `src/app/login/page.tsx`, `src/app/register/page.tsx`, `src/shared/infrastructure/auth/session.ts`, `src/app/api/auth/token/route.ts`) call `getAuthMode()` per request (`export const dynamic = "force-dynamic"` on layout/pages).
3. Client component `HeaderNav` receives `authMode` as a prop from `RootLayout` instead of reading `process.env` in the browser.
4. `@kinde-oss/kinde-auth-nextjs` server/middleware imports in `middleware.ts`, `session.ts`, and `api/auth/token/route.ts` are dynamically imported only when `authMode` is `"kinde"`, so `AUTH_MODE=local` runs without `KINDE_ISSUER_URL`.

## Real Build & Runtime Switching Experiment

### 1. Build

`pnpm build` currently fails type-checking on pre-existing errors in `src/features/ingress/domain/ingress.repository.ts` and `src/features/ingress/domain/ingress.service.ts`. For this experiment only, `typescript: { ignoreBuildErrors: true }` was temporarily added to `next.config.mjs` (reverted immediately after build via `git checkout -- next.config.mjs`, not committed), and dummy Kinde env vars were supplied for `/api/auth/[kindeAuth]` page-data collection. Neither `AUTH_MODE` nor `NEXT_PUBLIC_AUTH_MODE` was set during the build:

```text
$ API_INTERNAL_URL=http://localhost:4010 \
  KINDE_CLIENT_ID=dummy \
  KINDE_CLIENT_SECRET=dummy \
  KINDE_ISSUER_URL=https://example.kinde.com \
  KINDE_SITE_URL=http://localhost:3001 \
  KINDE_POST_LOGOUT_REDIRECT_URL=http://localhost:3001 \
  KINDE_POST_LOGIN_REDIRECT_URL=http://localhost:3001/dashboard \
  pnpm build
...
✓ Compiled successfully in 1662ms
  Skipping validation of types
...
Route (app)
┌ ƒ /
├ ƒ /_not-found
├ ƒ /api/auth/[kindeAuth]
├ ƒ /api/auth/sync
├ ƒ /api/auth/token
├ ƒ /api/local/login
├ ƒ /api/local/logout
├ ƒ /api/local/refresh
├ ƒ /api/local/register
├ ƒ /api/local/session
├ ƒ /chat
├ ƒ /dashboard
├ ƒ /login
├ ƒ /quarantine
├ ƒ /register
└ ƒ /settings

ƒ Proxy (Middleware)

ƒ  (Dynamic)  server-rendered on demand
```

### 2. Start with `AUTH_MODE=local`

```text
$ AUTH_MODE=local API_INTERNAL_URL=http://localhost:4010 ./node_modules/.bin/next start -p 3001
```

```text
$ curl -s -I http://localhost:3001/dashboard
HTTP/1.1 307 Temporary Redirect
location: /login
Date: Wed, 02 Dec 2026 07:59:36 GMT
Connection: keep-alive
Keep-Alive: timeout=5

$ curl -s -I http://localhost:3001/
HTTP/1.1 200 OK
Vary: rsc, next-router-state-tree, next-router-prefetch, next-router-segment-prefetch, Accept-Encoding
Link: </_next/static/media/d8aeca813a9ab546-s.p.18rizl4rsrl42.woff2>; rel=preload; as="font"; crossorigin=""; type="font/woff2"
X-Powered-By: Next.js
Cache-Control: private, no-cache, no-store, max-age=0, must-revalidate
Content-Type: text/html; charset=utf-8
Date: Wed, 02 Dec 2026 07:59:36 GMT
Connection: keep-alive
Keep-Alive: timeout=5
```

### 3. Restart SAME build with `AUTH_MODE=kinde` (NO rebuild)

```text
$ AUTH_MODE=kinde \
  KINDE_CLIENT_ID=dummy \
  KINDE_CLIENT_SECRET=dummy \
  KINDE_ISSUER_URL=https://example.kinde.com \
  KINDE_SITE_URL=http://localhost:3001 \
  KINDE_POST_LOGOUT_REDIRECT_URL=http://localhost:3001 \
  KINDE_POST_LOGIN_REDIRECT_URL=http://localhost:3001/dashboard \
  ./node_modules/.bin/next start -p 3001
```

```text
$ curl -s -I http://localhost:3001/dashboard
HTTP/1.1 307 Temporary Redirect
location: /api/auth/login
Date: Wed, 02 Dec 2026 07:59:50 GMT
Connection: keep-alive
Keep-Alive: timeout=5

$ curl -s -I http://localhost:3001/
HTTP/1.1 200 OK
Vary: rsc, next-router-state-tree, next-router-prefetch, next-router-segment-prefetch, Accept-Encoding
Link: </_next/static/media/d8aeca813a9ab546-s.p.18rizl4rsrl42.woff2>; rel=preload; as="font"; crossorigin=""; type="font/woff2"
X-Powered-By: Next.js
Cache-Control: private, no-cache, no-store, max-age=0, must-revalidate
Content-Type: text/html; charset=utf-8
Date: Wed, 02 Dec 2026 07:59:50 GMT
Connection: keep-alive
Keep-Alive: timeout=5
```

Note: `/` is the public landing page (not in `middleware.ts` `matcher`) and returns `200 OK` in both modes; protected routes such as `/dashboard` redirect to `/login` under `AUTH_MODE=local` and `/api/auth/login` under `AUTH_MODE=kinde` from the exact same build artifact.
