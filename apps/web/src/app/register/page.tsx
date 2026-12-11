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
  title: "Register - CashBuffer",
  description: "Create a CashBuffer household account",
};

const HERO_BAR_HEIGHTS = [12, 18, 14, 24, 20, 28, 22, 32, 26, 34, 28, 22];

export default async function RegisterPage() {
  if (getAuthMode() === "local") {
    const cookieStore = await cookies();
    if (cookieStore.get("cb_access")?.value) {
      redirect("/");
    }
    return <LocalAuthForm mode="register" />;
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
            <p className={styles.heroHeadline}>Start tracking clearly.</p>
            <p className={styles.heroCopy}>
              Set up your household workspace for real-time cash flow, budgets, and AI-assisted categorization.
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
          <h1 className={styles.formTitle}>Register for CashBuffer</h1>
          <p className={styles.formSubtitle}>
            Create a new household account or sign in to an existing one.
          </p>
          <div className={styles.actions}>
            <Link
              href="/api/auth/register"
              className={`btn btn-primary ${styles.actionBtn}`}
            >
              Register
            </Link>
            <Link
              href="/api/auth/login"
              className={`btn btn-secondary ${styles.actionBtn}`}
            >
              Sign In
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
