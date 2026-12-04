import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import { HeaderNav } from "@/shared/infrastructure/components/HeaderNav";
import { getAuthMode } from "@/shared/auth-mode";
import "./globals.css";

export const dynamic = "force-dynamic";

const plusJakartaSans = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});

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
    <html lang="en" className={plusJakartaSans.variable}>
      <body>
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>
        <HeaderNav authMode={authMode} />
        <main id="main-content" className="app-container" tabIndex={-1}>
          {children}
        </main>
      </body>
    </html>
  );
}
