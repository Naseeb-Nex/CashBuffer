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

describe("POST /api/local/logout", () => {
  it("clears both cb_access and cb_refresh cookies on success", async () => {
    let calledUrl = "";

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      calledUrl = input.toString();
      return new Response(JSON.stringify({ message: "Logged out" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const req = new Request("http://localhost/api/local/logout", {
      method: "POST",
      body: JSON.stringify({ refreshToken: "r1" }),
    });

    const res = await POST(req);
    const data = await res.json();
    const cookies = res.headers.getSetCookie();

    assert.equal(calledUrl, "http://mock-backend:8000/api/v1/auth/local/logout");
    assert.equal(res.status, 200);
    assert.deepEqual(data, { message: "Logged out" });
    assert.match(cookies[0], /^cb_access=; HttpOnly; SameSite=Lax; Max-Age=0; Path=\/$/);
    assert.match(cookies[1], /^cb_refresh=; HttpOnly; SameSite=Strict; Max-Age=0; Path=\/api\/auth$/);
  });

  it("maps logout error to status and { error: message }", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ message: "Invalid refresh token" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    const req = new Request("http://localhost/api/local/logout", {
      method: "POST",
      body: JSON.stringify({ refreshToken: "bad" }),
    });

    const res = await POST(req);
    const data = await res.json();

    assert.equal(res.status, 401);
    assert.deepEqual(data, { error: "Invalid refresh token" });
  });
});
