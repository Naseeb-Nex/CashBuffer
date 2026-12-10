import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { getAuthMode } from "./shared/auth-mode";

export default async function middleware(req: NextRequest) {
  const authMode = getAuthMode();

  if (authMode === "local" || authMode === "test") {
    // Check for access cookie
    const token = req.cookies.get("cb_access");
    const isAuthRoute = req.nextUrl.pathname.startsWith("/api/auth");
    const isLocalRoute = req.nextUrl.pathname.startsWith("/api/local");

    if (!token && !isAuthRoute && !isLocalRoute && req.nextUrl.pathname !== "/login") {
      return NextResponse.redirect(new URL("/login", req.url));
    }
    return NextResponse.next();
  }

  // Kinde
  const { withAuth } = await import("@kinde-oss/kinde-auth-nextjs/middleware");
  return withAuth(req);
}

export const config = {
  matcher: [
    "/dashboard",
    "/dashboard/:path*",
    "/quarantine",
    "/quarantine/:path*",
    "/ingress",
    "/ingress/:path*",
    "/settings",
    "/settings/:path*",
    "/categories",
    "/categories/:path*",
    "/chat",
    "/chat/:path*",
  ],
};
