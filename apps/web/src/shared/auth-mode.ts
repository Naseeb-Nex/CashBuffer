export type AuthMode = "kinde" | "local" | "test";

export function getAuthMode(): AuthMode {
  if (typeof process !== "undefined" && process.env) {
    const mode = process.env.AUTH_MODE;
    if (mode === "local" || mode === "test" || mode === "kinde") {
      return mode;
    }
  }
  return "kinde";
}
