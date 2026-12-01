import { NextResponse } from "next/server";

export async function POST(req: Request) {
  const { email, password } = await req.json();
  const res = await fetch("http://localhost:8000/api/v1/auth/local/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
  });
  if (!res.ok) return NextResponse.json({ error: "Registration failed" }, { status: 400 });
  return NextResponse.json({ message: "Registered" }, { status: 201 });
}
