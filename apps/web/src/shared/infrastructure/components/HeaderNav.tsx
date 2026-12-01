"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useKindeBrowserClient, LoginLink, LogoutLink } from "@kinde-oss/kinde-auth-nextjs";
import { clearTokenCache } from "../token-resolver.ts";
import { useLocalSession } from "../hooks/useLocalSession.ts";
import { getAuthMode } from "../../auth-mode.ts";

export function HeaderNav() {
  const pathname = usePathname();
  const router = useRouter();
  const authMode = getAuthMode();
  const kinde = useKindeBrowserClient();
  const local = useLocalSession();
  
  const isAuthenticated = authMode === "local" ? local.isAuthenticated : kinde.isAuthenticated;
  const user = authMode === "local" ? local.user : kinde.user;

  const handleLogout = async () => {
    if (authMode === "local") {
        await fetch("/api/local/logout", { method: "POST" });
        router.push("/login");
    } else {
        clearTokenCache();
    }
  };

  const isPublicLanding = pathname === "/";
  const links = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/quarantine", label: "Quarantine Review" },
    { href: "/settings", label: "Settings" },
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
              {authMode === "local" ? (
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
            {authMode === "local" ? (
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
