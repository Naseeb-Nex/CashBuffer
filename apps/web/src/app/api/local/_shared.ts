export function getBackendApiV1Url(): string {
  const base = (
    process.env.API_INTERNAL_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    "http://localhost:8000"
  ).replace(/\/$/, "");
  return base.endsWith("/api/v1") ? base : `${base}/api/v1`;
}

export function isSecureRequest(request: Request): boolean {
  const forwardedProto = request.headers.get("x-forwarded-proto");
  if (forwardedProto) {
    return forwardedProto.split(",")[0].trim() === "https";
  }
  return request.url.startsWith("https://");
}

function buildCookieHeader(
  name: string,
  value: string,
  opts: { sameSite: "Lax" | "Strict"; maxAge: number; path: string; secure: boolean }
): string {
  const parts = [
    `${name}=${value}`,
    "HttpOnly",
    `SameSite=${opts.sameSite}`,
    `Max-Age=${opts.maxAge}`,
    `Path=${opts.path}`,
  ];
  if (opts.secure) parts.push("Secure");
  return parts.join("; ");
}

export function appendAuthCookies(
  headers: Headers,
  accessToken: string,
  refreshToken: string,
  secure: boolean
): void {
  headers.append(
    "Set-Cookie",
    buildCookieHeader("cb_access", accessToken, {
      sameSite: "Lax",
      maxAge: 900,
      path: "/",
      secure,
    })
  );
  headers.append(
    "Set-Cookie",
    buildCookieHeader("cb_refresh", refreshToken, {
      sameSite: "Strict",
      maxAge: 1209600,
      path: "/api/auth",
      secure,
    })
  );
}

export function clearAuthCookies(headers: Headers, secure: boolean): void {
  headers.append(
    "Set-Cookie",
    buildCookieHeader("cb_access", "", {
      sameSite: "Lax",
      maxAge: 0,
      path: "/",
      secure,
    })
  );
  headers.append(
    "Set-Cookie",
    buildCookieHeader("cb_refresh", "", {
      sameSite: "Strict",
      maxAge: 0,
      path: "/api/auth",
      secure,
    })
  );
}

function getCookieValue(cookieHeader: string | null, name: string): string | null {
  if (!cookieHeader) return null;
  for (const part of cookieHeader.split(";")) {
    const [k, ...rest] = part.trim().split("=");
    if (k === name) return rest.join("=");
  }
  return null;
}

export function extractErrorMessage(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const obj = data as Record<string, unknown>;
    if (typeof obj.error === "string" && obj.error) return obj.error;
    if (typeof obj.detail === "string" && obj.detail) return obj.detail;
    if (typeof obj.message === "string" && obj.message) return obj.message;
  }
  return fallback || "Authentication failed";
}

export function applyTokensFromPayload(
  data: Record<string, unknown>,
  headers: Headers,
  secure: boolean
): void {
  const access = String(data.accessToken ?? data.access_token ?? "");
  const refresh = String(data.refreshToken ?? data.refresh_token ?? "");
  if (access && refresh) {
    appendAuthCookies(headers, access, refresh, secure);
  }
}

export async function proxyLocalAuth(
  request: Request,
  endpoint: string,
  options?: {
    method?: "GET" | "POST";
    onSuccess?: (data: Record<string, unknown>, headers: Headers, secure: boolean) => void;
  }
): Promise<Response> {
  const method = options?.method ?? "POST";
  let parsedBody: unknown;

  if (method === "POST") {
    const raw = await request.text();
    if (raw.trim()) {
      try {
        parsedBody = JSON.parse(raw);
      } catch {
        return Response.json({ error: "Invalid JSON body" }, { status: 400 });
      }
    }
  }

  const fetchHeaders: Record<string, string> = {};
  if (method === "POST") {
    fetchHeaders["Content-Type"] = "application/json";
  }

  const cookieHeader = request.headers.get("cookie");
  if (cookieHeader) {
    fetchHeaders["Cookie"] = cookieHeader;
  }

  const authHeader = request.headers.get("authorization");
  if (authHeader) {
    fetchHeaders["Authorization"] = authHeader;
  } else {
    const accessToken = getCookieValue(cookieHeader, "cb_access");
    if (accessToken) {
      fetchHeaders["Authorization"] = `Bearer ${accessToken}`;
    }
  }

  let backendRes: Response;
  try {
    backendRes = await fetch(`${getBackendApiV1Url()}/auth/local/${endpoint}`, {
      method,
      headers: fetchHeaders,
      ...(method === "POST" && parsedBody !== undefined
        ? { body: JSON.stringify(parsedBody) }
        : {}),
    });
  } catch {
    return Response.json(
      { error: "Authentication service unavailable" },
      { status: 502 }
    );
  }

  const data = (await backendRes.json().catch(() => ({}))) as Record<string, unknown>;

  if (!backendRes.ok) {
    return Response.json(
      { error: extractErrorMessage(data, backendRes.statusText) },
      { status: backendRes.status }
    );
  }

  const responseHeaders = new Headers();
  options?.onSuccess?.(data, responseHeaders, isSecureRequest(request));

  return Response.json(data, {
    status: backendRes.status,
    headers: responseHeaders,
  });
}
