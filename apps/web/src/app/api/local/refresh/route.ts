import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export async function POST() {
  const cookieStore = await cookies();
  const refresh = cookieStore.get("cb_refresh");
  if (!refresh) return NextResponse.json({ error: "Unauthorized" }, { status: 401 });

  cookieStore.set("cb_access", "mock-access-token-new", {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: 900,
  });
  return NextResponse.json({ message: "Refreshed" });
}
