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

describe("POST /api/local/register", () => {
  it("sets cb_access and cb_refresh cookies on successful registration", async () => {
    let calledUrl = "";
    const mockPayload = { accessToken: "reg-access", refreshToken: "reg-refresh" };

    globalThis.fetch = (async (input: RequestInfo | URL) => {
      calledUrl = input.toString();
      return new Response(JSON.stringify(mockPayload), {
        status: 201,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const req = new Request("http://localhost/api/local/register", {
      method: "POST",
      body: JSON.stringify({ email: "new@b.com", password: "secret" }),
    });

    const res = await POST(req);
    const data = await res.json();
    const cookies = res.headers.getSetCookie();

    assert.equal(calledUrl, "http://mock-backend:8000/api/v1/auth/local/register");
    assert.equal(res.status, 201);
    assert.deepEqual(data, mockPayload);
    assert.match(cookies[0], /^cb_access=reg-access; HttpOnly; SameSite=Lax; Max-Age=900; Path=\/$/);
    assert.match(cookies[1], /^cb_refresh=reg-refresh; HttpOnly; SameSite=Strict; Max-Age=1209600; Path=\/api\/auth$/);
  });

  it("maps backend registration error to status and { error: message }", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ message: "Email already in use" }), {
        status: 409,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    const req = new Request("http://localhost/api/local/register", {
      method: "POST",
      body: JSON.stringify({ email: "dup@b.com", password: "secret" }),
    });

    const res = await POST(req);
    const data = await res.json();

    assert.equal(res.status, 409);
    assert.deepEqual(data, { error: "Email already in use" });
  });
});
