# Auth Contract

## Overview
All `/auth/*` endpoints require Bearer token authentication in `test` and `local` modes unless specified. The API uses standard FastAPI `{"detail": "..."}` error structures.

## Endpoints

### GET /auth/mode
Returns the authentication mode configuration.
- **Auth Required:** No
- **Response:** `{"mode": "kinde" | "local" | "test", "registration_open": bool, "needs_bootstrap": bool}`

### POST /auth/register
Bootstrap the first user or register a new one.
- **Auth Required:** No (if bootstrap)
- **Request:** `{"email": "email@example.com", "password": "password123"}`
- **Success:** `201 Created`
- **Error:** `403 Forbidden` (if `ALLOW_REGISTRATION` is false), `409 Conflict` (duplicate email)

### POST /auth/login
Authenticate user and return tokens.
- **Auth Required:** No
- **Request:** `{"email": "email@example.com", "password": "password123"}`
- **Success:** `{"user": {"id": "uuid", "email": "email@example.com", "display_name": "name"}, "access_expires_at": "ISO8601", "refresh_expires_at": "ISO8601", "access_token": "...", "refresh_token": "..."}`
- **Error:** `401 Unauthorized` ("Invalid credentials" for any failure), `429 Too Many Requests` (retry-after)

### POST /auth/refresh
Rotate access and refresh tokens.
- **Auth Required:** No (expects `refresh_token` in body or cookie)
- **Request:** `{"refresh_token": "..."}`
- **Success:** Returns new token pair.
- **Error:** `401 Unauthorized` (invalid/reused token)

### POST /auth/logout
Revoke token family.
- **Auth Required:** Yes
- **Success:** `204 No Content`

### POST /auth/change-password
Change password and revoke all active sessions.
- **Auth Required:** Yes
- **Request:** `{"current_password": "...", "new_password": "..."}`
- **Success:** `204 No Content`

## MCP Compatibility
- **Algorithm:** `HS256`
- **Claims:** `{sub: "local:<uuid>", iat: int, exp: int, typ: "access"}`
- **Secret:** Must be reused across services for local authentication.

## Cookie Specification (Client-side)
- `cb_access`: Path=/, 15 min, HttpOnly, SameSite=Lax, Secure
- `cb_refresh`: Path=/api/auth, 14 days, HttpOnly, SameSite=Lax, Secure
