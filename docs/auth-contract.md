# Auth contract (web <> FastAPI)

Base URL `http://<api>/api/v1`. All `/auth/*` responses carry `Cache-Control: no-store`. Errors are FastAPI-shaped `{"detail": "<string>"}`. The web calls FastAPI with `Authorization: Bearer <access_token>`. FastAPI does NOT set cookies; the Next route handlers set them (see Cookies).

`AUTH_MODE` is one of `kinde | local | test` (required server setting). All `/auth/local/*` routes return `404 {"detail":"Not Found"}` unless `AUTH_MODE=local`.

## GET /auth/mode  (no auth, all modes)
200 `{"mode":"kinde|local|test","registration_open":bool,"needs_bootstrap":bool}`
`needs_bootstrap` = local mode and no user exists yet (first user may register). `registration_open` = needs_bootstrap OR `ALLOW_REGISTRATION=true`. For kinde/test both are false.

## POST /auth/local/register  (no auth)
Request `{"email":"a@b.com","password":""<12-128 chars>"}`
- 201 `{"user":{"id":""<uuid>","email":"a@b.com","display_name":null}}` (no tokens; the client then calls login)
- 403 `{"detail":"Registration is closed"}` (a user exists and ALLOW_REGISTRATION is false)
- 409 `{"detail":"Email already registered"}` (only reachable when registration is open; account enumeration accepted for self-host)
- 422 FastAPI validation error (bad email, password length outside 12-128)

## POST /auth/local/login  (no auth)
Request `{"email":"a@b.com","password":"..."}`
- 200 `{"user":{"id":""<uuid>","email":"a@b.com","display_name":null},"access_token":""<jwt>,"access_expires_at":""<ISO8601 UTC>,"refresh_token":""<opaque>,"refresh_expires_at":""<ISO8601 UTC>}`
- 401 `{"detail":"Invalid credentials"}` identical for unknown email, wrong password and a locked account (5 consecutive failures lock the account for a cool-down; still the same 401 body)
- 429 `{"detail":"Too many attempts"}` + header `Retry-After: <seconds>` (per-IP limiter)

## POST /auth/local/refresh  (no auth header; refresh token in body)
Request `{"refresh_token":""<opaque>}`
- 200 same body as login (new pair; the old refresh token is consumed: rotation)
- 401 `{"detail":"Invalid credentials"}` for unknown/expired/revoked token. Reusing an already-rotated token also returns 401 and revokes the whole session family.

## POST /auth/local/logout  (Bearer)
Request `{"refresh_token":""<opaque>}` (optional) -> 204, no body. Revokes that session family.

## POST /auth/local/change-password  (Bearer)
Request `{"current_password":"...","new_password":""<12-128 chars>"}`
- 204 no body; all sessions of the user are revoked (client must log in again)
- 401 `{"detail":"Invalid credentials"}` (wrong current password)
- 422 validation error (new password length)

## Access token (HS256 JWT)
Signed with `LOCAL_JWT_SECRET` (>= 32 chars). Claims `{"sub":"local:<uuid>","iat":<int>,"exp":<iat+900>,"typ":"access"}`. 15 minutes. Refresh token: opaque random string, 14 days, stored hashed (SHA-256) server side.
Any protected route with a missing/invalid/expired token: 401 `{"detail":"Unauthorized"}`.

## Cookies (set by the Next route handlers, not by FastAPI)
- `cb_access`: value access_token, `Path=/`, `Max-Age=900`, HttpOnly, SameSite=Lax, Secure when served over https
- `cb_refresh`: value refresh_token, `Path=/api/auth`, `Max-Age=1209600`, HttpOnly, SameSite=Lax, Secure when https
Logout clears both (`Max-Age=0`).

## MCP compatibility
The MCP service verifies HS256 with the same secret (`LOCAL_JWT_SECRET` used as its `JWT_SECRET`) and reads `sub`; our tokens satisfy that (HS256, `sub`, `exp`). Status: to be re-confirmed against the MCP service code before merge.
