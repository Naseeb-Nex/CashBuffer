import { NextResponse } from "next/server";

export async function POST(req: Request) {
  const { email, password } = await req.json();
  if (!email || !password) return NextResponse.json({ error: "Missing fields" }, { status: 400 });
  // Mock registration
  return NextResponse.json({ message: "User registered" }, { status: 201 });
}
