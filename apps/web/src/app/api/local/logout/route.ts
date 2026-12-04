import { clearAuthCookies, proxyLocalAuth } from "../_shared.ts";

export async function POST(request: Request): Promise<Response> {
  return proxyLocalAuth(request, "logout", {
    onSuccess: (_data, headers, secure) => {
      clearAuthCookies(headers, secure);
    },
  });
}
