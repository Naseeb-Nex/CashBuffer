import Link from "next/link";
import type { Metadata } from "next";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getAuthMode } from "@/shared/auth-mode";
import { LocalAuthForm } from "@/components/LocalAuthForm";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Register - CashBuffer",
  description: "Create a CashBuffer household account",
};

export default async function RegisterPage() {
  if (getAuthMode() === "local") {
    const cookieStore = await cookies();
    if (cookieStore.get("cb_access")?.value) {
      redirect("/");
    }
    return <LocalAuthForm mode="register" />;
  }

  return (
    <div className="login-container">
      <div className="card login-card">
        <div className="landing-card-badge" style={{ marginBottom: "var(--space-sm)" }}>
          CashBuffer Auth
        </div>
        <h1 className="login-title">Register for CashBuffer</h1>
        <p className="login-subtitle">
          Create a new household account or sign in to an existing one.
        </p>
        <div className="login-actions">
          <Link href="/api/auth/register" className="btn btn-primary">
            Register
          </Link>
          <Link href="/api/auth/login" className="btn btn-secondary">
            Sign In
          </Link>
        </div>
        <div style={{ marginTop: "var(--space-lg)", borderTop: "1px solid var(--border-subtle)", paddingTop: "var(--space-md)" }}>
          <Link href="/" className="nav-item" style={{ fontSize: "var(--font-caption-size)" }}>
            ← Back to Home
          </Link>
        </div>
      </div>
    </div>
  );
}
