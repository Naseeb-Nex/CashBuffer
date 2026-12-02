"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

interface LocalAuthFormProps {
  mode: "login" | "register";
}

export function LocalAuthForm({ mode }: LocalAuthFormProps) {
  const isLogin = mode === "login";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError("");

    try {
      const endpoint = isLogin ? "/api/local/login" : "/api/local/register";
      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(
          data.error || (isLogin ? "Login failed" : "Registration failed")
        );
      }

      router.push("/dashboard");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : isLogin
            ? "Login failed"
            : "Registration failed"
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="login-container">
      <div className="card login-card">
        <div className="landing-card-badge" style={{ marginBottom: "var(--space-sm)" }}>
          CashBuffer Local Auth
        </div>
        <h1 className="login-title">
          {isLogin ? "Sign In to CashBuffer" : "Create Account"}
        </h1>
        <p className="login-subtitle">
          {isLogin
            ? "Sign in with your email and password."
            : "Register a new local CashBuffer account."}
        </p>

        {error && (
          <div
            role="alert"
            style={{
              color: "#b91c1c",
              backgroundColor: "#fef2f2",
              border: "1px solid #fecaca",
              borderRadius: "6px",
              padding: "0.75rem 1rem",
              marginBottom: "1rem",
              fontSize: "0.875rem",
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <div>
            <label htmlFor="email" style={{ display: "block", fontSize: "0.875rem", fontWeight: 500, marginBottom: "0.25rem" }}>
              Email
            </label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              disabled={isLoading}
              style={{ width: "100%", padding: "0.5rem 0.75rem", border: "1px solid var(--border-subtle, #d1d5db)", borderRadius: "6px" }}
            />
          </div>

          <div>
            <label htmlFor="password" style={{ display: "block", fontSize: "0.875rem", fontWeight: 500, marginBottom: "0.25rem" }}>
              Password
            </label>
            <input
              id="password"
              name="password"
              type="password"
              autoComplete={isLogin ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              disabled={isLoading}
              style={{ width: "100%", padding: "0.5rem 0.75rem", border: "1px solid var(--border-subtle, #d1d5db)", borderRadius: "6px" }}
            />
          </div>

          <button type="submit" disabled={isLoading} className="btn btn-primary" style={{ width: "100%" }}>
            {isLoading
              ? isLogin
                ? "Signing in..."
                : "Creating account..."
              : isLogin
                ? "Sign In"
                : "Register"}
          </button>
        </form>

        <div style={{ marginTop: "var(--space-md)", fontSize: "var(--font-caption-size)" }}>
          {isLogin ? (
            <Link href="/register" className="nav-item">
              Need an account? Register
            </Link>
          ) : (
            <Link href="/login" className="nav-item">
              Already have an account? Sign In
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
