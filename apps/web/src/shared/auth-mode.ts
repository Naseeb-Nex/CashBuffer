export type AuthMode = "kinde" | "local" | "test";

export function getAuthMode(): AuthMode {
  return (process.env.NEXT_PUBLIC_AUTH_MODE as AuthMode) ?? "kinde";
}
