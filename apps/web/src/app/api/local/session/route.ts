import { proxyLocalAuth } from "../_shared.ts";

export async function GET(request: Request): Promise<Response> {
  return proxyLocalAuth(request, "session", { method: "GET" });
}
