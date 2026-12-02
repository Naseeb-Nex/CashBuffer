import { NextResponse } from "next/server";

export async function POST(request: Request) {
  const BACKEND = process.env.BACKEND_URL;
  const response = await fetch(`${BACKEND}/api/v1/auth/local/logout`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(await request.json()),
  });

  if (!response.ok) {
    const errorData = await response.json();
    return NextResponse.json({ error: errorData.message }, { status: response.status });
  }

  const headers = new Headers();
  headers.append('Set-Cookie', 'cb_access=; HttpOnly; SameSite=Lax; Max-Age=0; Path=/');
  headers.append('Set-Cookie', 'cb_refresh=; HttpOnly; SameSite=Strict; Max-Age=0; Path=/api/auth');

  return NextResponse.json({ message: 'Logged out successfully' }, { headers });
}
