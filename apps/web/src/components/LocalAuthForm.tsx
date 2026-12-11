"use client";

import { useState } from "react";
import Link from "next/link";
import {
  Card,
  GlassCard,
  IconArrowButton,
  Pill,
} from "@/shared/infrastructure/components/ui";
import styles from "./Auth.module.css";

interface LocalAuthFormProps {
  mode: "login" | "register";
}

const HERO_BAR_HEIGHTS = [12, 18, 14, 24, 20, 28, 22, 32, 26, 34, 28, 22];

export function LocalAuthForm({ mode }: LocalAuthFormProps) {
  const isLogin = mode === "login";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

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

      window.location.assign("/dashboard");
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
    <div className={styles.authShell}>
      <div className={styles.authGrid}>
        <GlassCard className={styles.heroCard}>
          <div className={styles.heroTop}>
            <Pill tone="light">CashBuffer Local Auth</Pill>
            <IconArrowButton href="/" ariaLabel="Back to Home" />
          </div>

          <div className={styles.heroBody}>
            <span className={styles.heroEyebrow}>Household Cash-Flow</span>
            <p className={styles.heroHeadline}>
              {isLogin ? "Welcome back." : "Start tracking clearly."}
            </p>
            <p className={styles.heroCopy}>
              {isLogin
                ? "Sign in to review balances, recurring obligations, and AI-categorized cash flow."
                : "Create a local household account to organize income, expenses, and savings targets."}
            </p>
          </div>

          <div className={styles.heroBars} aria-hidden="true">
            {HERO_BAR_HEIGHTS.map((height, index) => (
              <span
                key={index}
                className={`${styles.heroBar} ${
                  index >= 7 ? styles.heroBarAccent : ""
                }`.trim()}
                style={{ height: `${height}px` }}
              />
            ))}
          </div>
        </GlassCard>

        <Card elevated className={styles.formCard}>
          <h1 className={styles.formTitle}>
            {isLogin ? "Sign In to CashBuffer" : "Create Account"}
          </h1>
          <p className={styles.formSubtitle}>
            {isLogin
              ? "Sign in with your email and password."
              : "Register a new local CashBuffer account."}
          </p>

          {error && (
            <div
              role="alert"
              data-testid="auth-error"
              className={styles.errorAlert}
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className={styles.form}>
            <div className={styles.field}>
              <label htmlFor="email" className={styles.label}>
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
                placeholder="you@household.local"
                className={styles.input}
              />
            </div>

            <div className={styles.field}>
              <label htmlFor="password" className={styles.label}>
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
                placeholder="••••••••"
                className={styles.input}
              />
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className={`btn btn-primary ${styles.submitBtn}`}
            >
              {isLoading
                ? isLogin
                  ? "Signing in..."
                  : "Creating account..."
                : isLogin
                  ? "Sign In"
                  : "Register"}
            </button>
          </form>

          <div className={styles.footer}>
            {isLogin ? (
              <Link href="/register" className={styles.footerLink}>
                Need an account? Register
              </Link>
            ) : (
              <Link href="/login" className={styles.footerLink}>
                Already have an account? Sign In
              </Link>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
