import { NextResponse } from "next/server";

export async function GET(request: Request) {
  const BACKEND = process.env.BACKEND_URL;
  const response = await fetch(`${BACKEND}/api/v1/auth/local/session`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    const errorData = await response.json();
    return NextResponse.json({ error: errorData.message }, { status: response.status });
  }

  const data = await response.json();
  return NextResponse.json(data);
}
