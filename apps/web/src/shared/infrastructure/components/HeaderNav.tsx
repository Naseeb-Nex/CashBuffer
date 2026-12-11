"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useKindeBrowserClient, LoginLink, LogoutLink } from "@kinde-oss/kinde-auth-nextjs";
import { clearTokenCache } from "../token-resolver.ts";
import { useLocalSession } from "../hooks/useLocalSession.ts";
import type { AuthMode } from "../../auth-mode.ts";

export function HeaderNav({ authMode = "kinde" }: { authMode?: AuthMode }) {
  const pathname = usePathname();
  const isLocal = authMode === "local" || authMode === "test";
  const kinde = useKindeBrowserClient();
  const local = useLocalSession(isLocal, pathname);

  const isAuthenticated = isLocal ? local.isAuthenticated : kinde.isAuthenticated;
  const user = isLocal ? local.user : kinde.user;

  const handleLogout = async () => {
    if (isLocal) {
      await fetch("/api/local/logout", { method: "POST" });
      window.location.assign("/login");
    } else {
      clearTokenCache();
    }
  };

  const isPublicLanding = pathname === "/";
  const links = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/quarantine", label: "Quarantine Review" },
    { href: "/settings", label: "Settings" },
    { href: "/categories", label: "Categories" },
    { href: "/chat", label: "AI Financial Chat" },
  ];

  const initials = (user?.email?.[0] ?? "C").toUpperCase();

  return (
    <header className="header-bar nm-header" role="banner">
      <div className="nav-auth-container">
        <div className="brand nm-brand">
          <Link href="/" className="nm-brand">
            <span className="nm-brand-mark" aria-hidden="true">
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <rect x="2" y="3" width="12" height="10" rx="2.5" stroke="currentColor" strokeWidth="1.6" />
                <circle cx="10.5" cy="8" r="1.3" fill="currentColor" />
              </svg>
            </span>
            <span>CashBuffer</span>
          </Link>
        </div>

        <nav aria-label="Main Navigation" className="nm-nav-pill">
          {links.map((link) => {
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`nav-item nm-nav-item ${isActive ? "active" : ""}`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        {isAuthenticated ? (
          <div className="nav-user-profile nm-header-actions">
            <Link href="/quarantine" className="nm-icon-btn" aria-label="Notifications & Quarantine">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
                <path d="M13.73 21a2 2 0 0 1-3.46 0" />
              </svg>
            </Link>
            <Link href="/settings" className="nm-icon-btn" aria-label="Settings">
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="3" />
                <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.77 1 1.4 1.09H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
              </svg>
            </Link>
            <span className="nm-avatar" title={user?.email || "Account"} aria-label={user?.email || "Account"}>
              {initials}
            </span>
            <span className="user-email-badge" title={user?.email}>{user?.email || "Account"}</span>
            {isLocal ? (
              <button onClick={handleLogout} className="btn btn-secondary btn-sm">Logout</button>
            ) : (
              <LogoutLink className="btn btn-secondary btn-sm" onClick={() => clearTokenCache()}>Logout</LogoutLink>
            )}
          </div>
        ) : (
          <div className="nm-header-actions">
            {isLocal ? (
              <Link href="/login" className="btn btn-primary btn-sm">Login</Link>
            ) : (
              <LoginLink className="btn btn-primary btn-sm">Login</LoginLink>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
