import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Read non-sensitive session_hint cookie (format: "1:<role>")
  const sessionHint = request.cookies.get("session_hint")?.value;
  const isAuthenticated = Boolean(sessionHint);
  const role = sessionHint ? sessionHint.split(":")[1] : null;

  const isAuthPage =
    pathname.startsWith("/login") ||
    pathname.startsWith("/register") ||
    pathname.startsWith("/forgot-password");

  const isPublicPage =
    isAuthPage ||
    pathname.startsWith("/reset-password") ||
    pathname.startsWith("/verify-email") ||
    pathname.startsWith("/accept-invite") ||
    pathname.startsWith("/design") ||
    pathname.startsWith("/api");

  // 1. If unauthenticated user attempts to visit protected route -> redirect to /login
  if (!isAuthenticated && !isPublicPage) {
    const loginUrl = new URL("/login", request.url);
    if (pathname !== "/") {
      loginUrl.searchParams.set("redirect", pathname);
    }
    return NextResponse.redirect(loginUrl);
  }

  // 2. If already authenticated user visits /login, /register, or /forgot-password -> redirect based on role
  if (isAuthenticated && isAuthPage) {
    if (role === "customer") {
      return NextResponse.redirect(new URL("/portal", request.url));
    }
    return NextResponse.redirect(new URL("/", request.url));
  }

  // 3. Role-based routing: Customer should not access internal admin/staff shell
  if (
    isAuthenticated &&
    role === "customer" &&
    !pathname.startsWith("/portal") &&
    !isPublicPage
  ) {
    return NextResponse.redirect(new URL("/portal", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    /*
     * Match all request paths except for the ones starting with:
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - favicon.ico (favicon file)
     */
    "/((?!_next/static|_next/image|favicon.ico).*)",
  ],
};
