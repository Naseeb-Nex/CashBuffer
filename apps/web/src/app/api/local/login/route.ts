import { NextResponse } from "next/server";

export async function POST(request: Request) {
  const BACKEND = process.env.BACKEND_URL;
  const body = await request.json();
  const response = await fetch(`${BACKEND}/api/v1/auth/local/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const errorData = await response.json();
    return NextResponse.json({ error: errorData.message }, { status: response.status });
  }

  const data = await response.json();
  const isSecure = process.env.NODE_ENV === 'production' || request.headers.get('x-forwarded-proto') === 'https';

  const headers = new Headers();
  headers.append('Set-Cookie', `cb_access=${data.accessToken}; HttpOnly; SameSite=Lax; Max-Age=900; Path=/;${isSecure ? ' Secure;' : ''}`);
  headers.append('Set-Cookie', `cb_refresh=${data.refreshToken}; HttpOnly; SameSite=Strict; Max-Age=1209600; Path=/api/auth;${isSecure ? ' Secure;' : ''}`);

  return NextResponse.json(data, { headers });
}
