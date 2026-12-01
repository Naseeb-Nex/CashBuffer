import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export async function POST(req: Request) {
  const { email, password } = await req.json();
  const res = await fetch("http://localhost:8000/api/v1/auth/local/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
  });
  
  if (!res.ok) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  
  const cookieStore = await cookies();
  // Simplified for mock contract
  cookieStore.set("cb_access", "mock-token", { httpOnly: true, secure: true, sameSite: "lax", path: "/", maxAge: 900 });
  return NextResponse.json({ message: "Logged in" });
}
