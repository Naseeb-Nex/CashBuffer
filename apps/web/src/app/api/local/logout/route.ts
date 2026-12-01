import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export async function POST() {
  const cookieStore = await cookies();
  cookieStore.delete("cb_access");
  cookieStore.delete("cb_refresh");
  return NextResponse.json({ message: "Logged out" });
}
