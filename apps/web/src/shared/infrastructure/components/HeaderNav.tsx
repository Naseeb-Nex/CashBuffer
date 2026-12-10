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

  return (
    <header className="header-bar" role="banner">
      <div className="brand"><Link href="/"><span>CashBuffer</span></Link></div>
      <nav aria-label="Main Navigation">
        {isAuthenticated ? (
          <div className="nav-auth-container">
            <ul className="nav-links">
              {links.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className={`nav-item ${pathname === link.href ? "active" : ""}`}>{link.label}</Link>
                </li>
              ))}
            </ul>
            <div className="nav-user-profile">
              <span className="user-email-badge" title={user?.email}>{user?.email || "Account"}</span>
              {isLocal ? (
                <button onClick={handleLogout} className="btn btn-secondary btn-sm">Logout</button>
              ) : (
                <LogoutLink className="btn btn-secondary btn-sm" onClick={() => clearTokenCache()}>Logout</LogoutLink>
              )}
            </div>
          </div>
        ) : (
           <div className="nav-auth-container">
            {links.map((link) => (
                <Link key={link.href} href={link.href} className="nav-item">{link.label}</Link>
            ))}
            {isLocal ? (
                <Link href="/login" className="btn btn-primary btn-sm">Login</Link>
            ) : (
                <LoginLink className="btn btn-primary btn-sm">Login</LoginLink>
            )}
           </div>
        )}
      </nav>
    </header>
  );
}
