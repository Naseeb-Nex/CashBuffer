import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { POST } from "./route.ts";

const originalFetch = globalThis.fetch;
const originalEnv = { ...process.env };

beforeEach(() => {
  process.env.API_INTERNAL_URL = "http://mock-backend:8000";
  delete process.env.NEXT_PUBLIC_API_URL;
  (process.env as Record<string, string | undefined>).NODE_ENV = "test";
});

afterEach(() => {
  globalThis.fetch = originalFetch;
  process.env = { ...originalEnv };
});

describe("POST /api/local/login", () => {
  it("forwards login to backend and sets cb_access and cb_refresh cookies", async () => {
    let calledUrl = "";
    const mockPayload = {
      accessToken: "access-123",
      refreshToken: "refresh-456",
      user: { id: "u1", email: "a@b.com" },
    };

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      calledUrl = input.toString();
      return new Response(JSON.stringify(mockPayload), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const req = new Request("http://localhost/api/local/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: "a@b.com", password: "secret" }),
    });

    const res = await POST(req);
    const data = await res.json();
    const cookies = res.headers.getSetCookie();

    assert.equal(calledUrl, "http://mock-backend:8000/api/v1/auth/local/login");
    assert.equal(res.status, 200);
    assert.deepEqual(data, mockPayload);
    assert.equal(cookies.length, 2);
    assert.match(cookies[0], /^cb_access=access-123; HttpOnly; SameSite=Lax; Max-Age=900; Path=\/$/);
    assert.match(cookies[1], /^cb_refresh=refresh-456; HttpOnly; SameSite=Strict; Max-Age=1209600; Path=\/api\/auth$/);
  });

  it("sets Secure attribute when x-forwarded-proto is https or NODE_ENV is production", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ accessToken: "a", refreshToken: "r" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    const req = new Request("http://localhost/api/local/login", {
      method: "POST",
      headers: { "x-forwarded-proto": "https" },
      body: JSON.stringify({ email: "a@b.com", password: "secret" }),
    });

    const res = await POST(req);
    const cookies = res.headers.getSetCookie();

    assert.match(cookies[0], /; Secure$/);
    assert.match(cookies[1], /; Secure$/);
  });

  it("maps backend error to status and { error: message }", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ detail: "Invalid credentials" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    const req = new Request("http://localhost/api/local/login", {
      method: "POST",
      body: JSON.stringify({ email: "a@b.com", password: "wrong" }),
    });

    const res = await POST(req);
    const data = await res.json();

    assert.equal(res.status, 401);
    assert.deepEqual(data, { error: "Invalid credentials" });
  });
});
