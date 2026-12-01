import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export async function POST(req: Request) {
  const { email, password } = await req.json();

  // Mock implementation for development/testing
  // In real local mode this would validate against the database
  if (email === "test@example.com" && password === "password") {
    const cookieStore = await cookies();
    cookieStore.set("cb_access", "mock-access-token", {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: 900, // 15 minutes
    });
    
    return NextResponse.json({ message: "Logged in" }, { status: 200 });
  }

  return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
}
