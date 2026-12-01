# Auth Contract

## Overview
CashBuffer auth modes: `kinde`, `local`, `test`.

## API Endpoints

### GET /api/v1/auth/mode
Returns current auth mode.
- Response: `{"mode": "kinde" | "local" | "test"}`
- Status: 200

### POST /api/v1/auth/local/register
- Body: `{"email": "...", "password": "..."}`
- Response: `{"message": "User registered"}`
- Status: 201 | 400 (Validation) | 404 (Auth mode not local)

### POST /api/v1/auth/local/login
- Body: `{"email": "...", "password": "..."}`
- Set-Cookie: `access_token=...; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=900`
- Set-Cookie: `refresh_token=...; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=1209600`
- Status: 200 | 401 | 404

### POST /api/v1/auth/local/refresh
- Cookie: `refresh_token`
- Response: New `access_token` cookie.
- Status: 200 | 401

### POST /api/v1/auth/local/logout
- Set-Cookie: `access_token=; Max-Age=0`, `refresh_token=; Max-Age=0`
- Status: 200

### POST /api/v1/auth/local/change-password
- Body: `{"old": "...", "new": "..."}`
- Status: 200 | 401

## Error Handling
- 401 Unauthorized: `{"error": "Unauthorized"}` (identical body for all 401s)
- 404 Not Found: Returned for `/local/*` routes when not in `local` mode.
- Cache-Control: `no-store` on all auth routes.
