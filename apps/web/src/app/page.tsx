import Link from "next/link";
import type { Metadata } from "next";
import { getAuthMode } from "@/shared/auth-mode";
import {
  BigAmount,
  Card,
  CardHeader,
  GlassCard,
  Pill,
} from "@/shared/infrastructure/components/ui";
import styles from "./LandingPage.module.css";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "CashBuffer - Household Cash-Flow Tracking & AI Assistant",
  description:
    "Pure-precision household cash-flow intelligence. Automated Gmail receipt ingestion, smart categorization with quarantine review, and an autonomous AI financial assistant.",
};

const PREVIEW_BAR_HEIGHTS = [24, 34, 28, 42, 32, 48, 38, 62, 54, 72, 60, 86, 74, 96, 82];

export default function LandingPage() {
  const authMode = getAuthMode();
  const loginHref = authMode === "local" || authMode === "test" ? "/login" : "/api/auth/login";
  return (
    <div className={styles.page}>
      {/* Hero Section */}
      <section className={styles.hero} aria-labelledby="hero-title">
        <div className={styles.heroCopy}>
          <Pill>Household Intelligence</Pill>
          <h1 id="hero-title" className={styles.heroTitle}>
            Cycle-accurate cash flow for your household.
          </h1>
          <p className={styles.heroSubtitle}>
            Real-time tracking of family cash flow, automated receipt ingestion, and an autonomous AI financial assistant keeping your liquid buffer intact.
          </p>
          <div className={styles.heroActions}>
            <Link href={loginHref} className="btn btn-primary">
              Login
            </Link>
          </div>
        </div>

        <div className={styles.heroShowcase}>
          <GlassCard className={styles.glassHeroCard}>
            <CardHeader
              title="Liquid buffer"
              actionHref={loginHref}
              actionAriaLabel="Login to CashBuffer"
            />
            <div className={styles.glassAmountRow}>
              <div className={styles.glassMeta}>
                <BigAmount value={25230} size="lg" />
                <div className={styles.glassPills}>
                  <Pill tone="light" trend="up">
                    10%
                  </Pill>
                  <Pill tone="light">+$2,780.00</Pill>
                </div>
              </div>
              <div className={styles.miniBars} aria-hidden="true">
                {PREVIEW_BAR_HEIGHTS.map((height, index) => (
                  <span
                    key={index}
                    className={styles.miniBar}
                    style={{ height: `${height}%` }}
                  />
                ))}
              </div>
            </div>
          </GlassCard>

          <div className={styles.miniStatsGrid}>
            <Card className={styles.miniStatCard}>
              <div className={styles.miniStatHeader}>
                <span className={styles.miniStatLabel}>Income</span>
                <Pill trend="up">10%</Pill>
              </div>
              <BigAmount value={2436} size="sm" />
            </Card>
            <Card className={styles.miniStatCard}>
              <div className={styles.miniStatHeader}>
                <span className={styles.miniStatLabel}>Expense</span>
                <Pill trend="down">2%</Pill>
              </div>
              <BigAmount value={1359} size="sm" />
            </Card>
          </div>
        </div>
      </section>

      {/* Feature Cards Section */}
      <section className={styles.features} aria-labelledby="features-title">
        <div className={styles.featuresHeader}>
          <Pill>Core Architecture</Pill>
          <h2 id="features-title" className={styles.sectionTitle}>
            Engineered for clarity and zero data loss.
          </h2>
        </div>

        <div className={styles.cardsGrid}>
          {/* Card 1: Automatic Gmail Ingestion */}
          <Card className={styles.featureCard}>
            <div className={styles.featureCardBody}>
              <Pill>01 · Ingestion</Pill>
              <h3 className={styles.featureTitle}>Automatic Gmail Ingestion</h3>
              <p className={styles.featureCopy}>
                Streamline transaction capture with read-only inbox triggers. Digital receipts, subscription renewals, and bank alerts parse into structured records instantaneously without manual entry.
              </p>
            </div>
            <div className={styles.featureMeta}>
              <span>Read-only OAuth</span>
              <span className={styles.dotSep} aria-hidden="true">·</span>
              <span>Near-realtime</span>
            </div>
          </Card>

          {/* Card 2: Smart Categorization & Quarantine Review */}
          <Card className={styles.featureCard}>
            <div className={styles.featureCardBody}>
              <Pill>02 · Quarantine</Pill>
              <h3 className={styles.featureTitle}>Smart Categorization & Quarantine Review</h3>
              <p className={styles.featureCopy}>
                High-confidence expenses match deterministic rules automatically. Ambiguous vendor strings route to a dedicated quarantine queue for rapid, one-tap household review.
              </p>
            </div>
            <div className={styles.featureMeta}>
              <span>Deterministic rules</span>
              <span className={styles.dotSep} aria-hidden="true">·</span>
              <span>Zero data loss</span>
            </div>
          </Card>

          {/* Card 3: AI Financial Assistant */}
          <Card className={styles.featureCard}>
            <div className={styles.featureCardBody}>
              <Pill>03 · Assistant</Pill>
              <h3 className={styles.featureTitle}>AI Financial Assistant</h3>
              <p className={styles.featureCopy}>
                Conversational intelligence powered by strict household context. Query burn rates, upcoming cash obligations, and budget runway in plain language without exporting spreadsheets.
              </p>
            </div>
            <div className={styles.featureMeta}>
              <span>Multi-tenant safe</span>
              <span className={styles.dotSep} aria-hidden="true">·</span>
              <span>Natural language</span>
            </div>
          </Card>
        </div>
      </section>

      {/* Short Footer */}
      <footer className={styles.footer} role="contentinfo">
        <div className={styles.footerBrand}>
          <span className={styles.footerBrandName}>CashBuffer</span>
          <span className={styles.footerTagline}>Household cash-flow tracking and AI assistant</span>
        </div>
        <div className={styles.footerCopy}>
          <span>&copy; 2026 CashBuffer. All rights reserved.</span>
        </div>
      </footer>
    </div>
  );
}
