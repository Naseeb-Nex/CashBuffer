export type AuthMode = "kinde" | "local" | "test";

export function getAuthMode(): AuthMode {
  // Edge runtime safe access
  if (typeof process !== "undefined" && process.env) {
      return (process.env.NEXT_PUBLIC_AUTH_MODE as AuthMode) ?? "kinde";
  }
  return "kinde";
}
