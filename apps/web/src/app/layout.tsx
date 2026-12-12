import type { Metadata } from "next";
import { HeaderNav } from "@/shared/infrastructure/components/HeaderNav";
import { getAuthMode } from "@/shared/auth-mode";
import "./globals.css";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "CashBuffer - Household Financial Management",
  description: "Clean Architecture Household Cash Flow & Expense Tracker with AI Assistant",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const authMode = getAuthMode();
  return (
    <html lang="en">
      <body>
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <div className="nm-shell">
          <div className="nm-app-frame">
            <HeaderNav authMode={authMode} />
            <main id="main-content" className="app-container" tabIndex={-1}>
              {children}
            </main>
          </div>
        </div>
      </body>
    </html>
  );
}
