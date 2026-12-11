import Link from "next/link";
import type { Metadata } from "next";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getAuthMode } from "@/shared/auth-mode";
import { LocalAuthForm } from "@/components/LocalAuthForm";
import {
  Card,
  GlassCard,
  IconArrowButton,
  Pill,
} from "@/shared/infrastructure/components/ui";
import styles from "@/components/Auth.module.css";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Login - CashBuffer",
  description: "Sign in to CashBuffer household cash-flow tracking",
};

const HERO_BAR_HEIGHTS = [12, 18, 14, 24, 20, 28, 22, 32, 26, 34, 28, 22];

export default async function LoginPage() {
  if (getAuthMode() === "local") {
    const cookieStore = await cookies();
    if (cookieStore.get("cb_access")?.value) {
      redirect("/");
    }
    return <LocalAuthForm mode="login" />;
  }

  return (
    <div className={styles.authShell}>
      <div className={styles.authGrid}>
        <GlassCard className={styles.heroCard}>
          <div className={styles.heroTop}>
            <Pill tone="light">CashBuffer Auth</Pill>
            <IconArrowButton href="/" ariaLabel="Back to Home" />
          </div>

          <div className={styles.heroBody}>
            <span className={styles.heroEyebrow}>Household Cash-Flow</span>
            <p className={styles.heroHeadline}>Welcome back.</p>
            <p className={styles.heroCopy}>
              Access your household cash-flow intelligence, spending analytics, and autonomous AI assistant.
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
          <h1 className={styles.formTitle}>Sign In to CashBuffer</h1>
          <p className={styles.formSubtitle}>
            Household cash-flow intelligence and autonomous AI assistant. Sign in with your account or register a new household.
          </p>
          <div className={styles.actions}>
            <Link
              href="/api/auth/login"
              className={`btn btn-primary ${styles.actionBtn}`}
            >
              Sign In
            </Link>
            <Link
              href="/api/auth/register"
              className={`btn btn-secondary ${styles.actionBtn}`}
            >
              Register
            </Link>
          </div>
          <div className={styles.footer}>
            <Link href="/" className={styles.footerLink}>
              ← Back to Home
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
