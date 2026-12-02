import { describe, it, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { GET } from "./route.ts";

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

describe("GET /api/local/session", () => {
  it("forwards cb_access cookie as Bearer token and returns user JSON", async () => {
    let calledUrl = "";
    let authHeader = "";
    const mockUser = { user: { id: "u1", email: "test@example.com" } };

    globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
      calledUrl = input.toString();
      authHeader = (init?.headers as Record<string, string>)["Authorization"] ?? "";
      return new Response(JSON.stringify(mockUser), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }) as typeof fetch;

    const req = new Request("http://localhost/api/local/session", {
      method: "GET",
      headers: { Cookie: "cb_access=token-xyz" },
    });

    const res = await GET(req);
    const data = await res.json();

    assert.equal(calledUrl, "http://mock-backend:8000/api/v1/auth/local/session");
    assert.equal(authHeader, "Bearer token-xyz");
    assert.equal(res.status, 200);
    assert.deepEqual(data, mockUser);
  });

  it("returns 401 with { error: message } when backend rejects session", async () => {
    globalThis.fetch = (async () =>
      new Response(JSON.stringify({ detail: "Unauthorized" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })) as typeof fetch;

    const req = new Request("http://localhost/api/local/session", {
      method: "GET",
    });

    const res = await GET(req);
    const data = await res.json();

    assert.equal(res.status, 401);
    assert.deepEqual(data, { error: "Unauthorized" });
  });
});
