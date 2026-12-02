import { applyTokensFromPayload, proxyLocalAuth } from "../_shared.ts";

export async function POST(request: Request): Promise<Response> {
  return proxyLocalAuth(request, "refresh", {
    onSuccess: applyTokensFromPayload,
  });
}
