## Authentication Service Contract

### Overview
CashBuffer auth modes: `kinde`, `local`, `test`.
All auth routes enforce `Cache-Control: no-store`.

### Common Error Responses
- 401 Unauthorized: `{"error": "Unauthorized"}`
- 404 Not Found: Returned for `/local/*` endpoints if `AUTH_MODE != "local"`.

### Endpoints

#### GET /api/v1/auth/mode
Returns current configured authentication mode.
- Response: `{"mode": "kinde" | "local" | "test"}`
- Status: 200

#### POST /api/v1/auth/local/register
Registers a new local account.
- Request: `{"email": "...", "password": "..."}`
- Response: `{"message": "User registered"}`
- Status: 201 | 400 (Validation Error) | 404 (If mode != local)

#### POST /api/v1/auth/local/login
Authenticates user and returns tokens via cookies.
- Request: `{"email": "...", "password": "..."}`
- Response: `{"message": "Login successful"}`
- Set-Cookie: 
  - `access_token`: `HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=900` (15 min)
  - `refresh_token`: `HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=1209600` (14 days)
- Status: 200 | 401 (Invalid Credentials) | 404 (If mode != local)

#### POST /api/v1/auth/local/refresh
Refreshes access token.
- Cookie (Required): `refresh_token`
- Response: Sets new `access_token` cookie.
- Status: 200 | 401

#### POST /api/v1/auth/local/logout
Clears auth cookies.
- Set-Cookie: `access_token=; Max-Age=0; Path=/`, `refresh_token=; Max-Age=0; Path=/`
- Status: 200

#### POST /api/v1/auth/local/change-password
Updates password.
- Request: `{"old": "...", "new": "..."}`
- Status: 200 | 401
