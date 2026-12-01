import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export async function GET() {
  const cookieStore = await cookies();
  const token = cookieStore.get("cb_access");
  if (!token) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
  
  // Return mocked session for now
  return NextResponse.json({
    status: "synchronized",
    user: { id: "mock-user-1", email: "test@example.com" },
  });
}
