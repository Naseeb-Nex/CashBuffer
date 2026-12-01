import { getAuthenticatedUser } from "@/shared/infrastructure/auth/session.ts";

export default async function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // Synchronize authenticated user with backend on access
  await getAuthenticatedUser();
  return <>{children}</>;
}
