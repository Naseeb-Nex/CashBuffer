import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { POST } from "./route.ts";

const originalFetch = globalThis.fetch;
const originalEnv = { ...process.env };

beforeEach(() => {
  process.env.API_INTERNAL_URL = "http://mock-backend:8000";
  (process.env as Record<string, string | undefined>).NODE_ENV = "test";
});

afterEach(() => {
  globalThis.fetch = originalFetch;
  process.env = { ...originalEnv };
});

describe("POST /api/local/refresh", () => {
  it("rotates both cb_access and cb_refresh cookies", async () => {
    let calledUrl = "";
    const mockPayload = { accessToken: "new-access", refreshToken: "new-refresh" };

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      calledUrl = input.toString();
      return new Response(JSON.stringify(mockPayload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const req = new Request("http://localhost/api/local/refresh", {
      method: "POST",
      body: JSON.stringify({ refreshToken: "old-refresh" }),
    });

    const res = await POST(req);
    const data = await res.json();
    const cookies = res.headers.getSetCookie();

    assert.equal(calledUrl, "http://mock-backend:8000/api/v1/auth/local/refresh");
    assert.equal(res.status, 200);
    assert.deepEqual(data, mockPayload);
    assert.match(cookies[0], /^cb_access=new-access; HttpOnly; SameSite=Lax; Max-Age=900; Path=\/$/);
    assert.match(cookies[1], /^cb_refresh=new-refresh; HttpOnly; SameSite=Strict; Max-Age=1209600; Path=\/api\/auth$/);
  });

  it("maps refresh error to status and { error: message }", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ message: "Invalid refresh token" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    const req = new Request("http://localhost/api/local/refresh", {
      method: "POST",
      body: JSON.stringify({ refreshToken: "bad-token" }),
    });

    const res = await POST(req);
    const data = await res.json();

    assert.equal(res.status, 401);
    assert.deepEqual(data, { error: "Invalid refresh token" });
  });
});
